"""helpdesk: AI triage for IT tickets, with a technician approving every reply."""

from __future__ import annotations

import argparse
import json
import re
import sys
import textwrap
from datetime import datetime
from pathlib import Path

import anthropic

from . import __version__
from .kb import load, search
from .offline import triage_offline
from .triage import Ticket, TriageError, triage_with_claude

ROOT = Path(__file__).resolve().parent.parent


class TicketFileError(Exception):
    pass


def load_tickets(path: Path) -> list[Ticket]:
    if path.suffix.lower() == ".json":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as e:
            raise TicketFileError(f"{path.name} isn't valid JSON: {e}") from e
        if not isinstance(data, list):
            raise TicketFileError(f"{path.name} should hold a list of tickets")
        tickets = []
        for n, row in enumerate(data, 1):
            if not isinstance(row, dict) or not all(row.get(k) not in (None, "") for k in ("id", "subject")):
                raise TicketFileError(f"{path.name}: ticket {n} needs at least an id and a subject")
            fields = {k: str(v) for k, v in row.items() if k in Ticket.__dataclass_fields__}
            tickets.append(Ticket(**{"body": "", **fields}))
        return tickets
    text = path.read_text(encoding="utf-8")
    subject, _, body = text.partition("\n")
    return [Ticket(id=path.stem, subject=subject.removeprefix("Subject:").strip(), body=body.strip())]


def show(ticket: Ticket, result) -> str:
    def wrap(text: str, indent: str = "  ") -> str:
        return textwrap.fill(text, 96, initial_indent=indent, subsequent_indent=indent + "  ")

    lines = [f"Ticket {ticket.id}: {ticket.subject}",
             f"  {result.priority} · {result.category} · confidence {result.confidence} · {result.source}",
             wrap(result.summary)]
    if result.escalate:
        lines.append(wrap(f"ESCALATE: {result.escalate_reason}"))
    lines.append("  Suggested steps" + (f" (from {', '.join(result.kb_articles_used)})" if result.kb_articles_used else "") + ":")
    lines += [wrap(f"{i}. {s}", "    ") for i, s in enumerate(result.suggested_steps, 1)]
    if result.missing_info:
        lines.append("  Ask for:")
        lines += [wrap(f"- {m}", "    ") for m in result.missing_info]
    lines.append("  Draft reply:")
    lines += [wrap(p, "    ") for p in result.draft_reply.split("\n") if p.strip()]
    lines += [wrap(f"note: {n}") for n in result.notes]
    return "\n".join(lines)


def outbox_name(ticket_id: str) -> str:
    """A safe file name for a ticket id that came from outside, so '../x' can't write outside the outbox."""
    name = re.sub(r"[^A-Za-z0-9._-]", "_", ticket_id).strip("._") or "ticket"
    return name[:100] + ".txt"


def review(result, outbox: Path, ask=input) -> str:
    """Approve, edit or reject the draft. Approved replies are saved for the technician to send."""
    while True:
        choice = ask("  [a]pprove, [e]dit, [r]eject? ").strip().lower()[:1]
        if choice == "r":
            return "rejected"
        if choice == "e":
            print("  Type the new reply. End with a line containing only a period.")
            lines = []
            while (line := ask("  > ")) != ".":
                lines.append(line)
            result.draft_reply = "\n".join(lines)
            choice = "a"
        if choice == "a":
            outbox.mkdir(parents=True, exist_ok=True)
            path = outbox / outbox_name(result.ticket_id)
            path.write_text(f"Ticket {result.ticket_id} · approved {datetime.now():%Y-%m-%d %H:%M}\n\n{result.draft_reply}\n",
                            encoding="utf-8")
            return f"approved, saved to {path}"


def main(argv: list[str] | None = None, client=None, ask=input) -> int:
    p = argparse.ArgumentParser(prog="helpdesk", description=__doc__)
    p.add_argument("tickets", type=Path, nargs="?", default=ROOT / "samples" / "tickets.json",
                   help="a .json list of tickets or a .txt ticket (first line is the subject)")
    p.add_argument("--kb", type=Path, default=ROOT / "kb", help="folder of knowledge base articles")
    p.add_argument("--demo", action="store_true", help="use built-in rules instead of Claude (no API key needed)")
    p.add_argument("--only", help="triage just this ticket id")
    p.add_argument("--effort", choices=["low", "medium", "high"], default="medium")
    p.add_argument("--review", action="store_true", help="approve, edit or reject each draft reply")
    p.add_argument("--outbox", type=Path, default=Path("outbox"), help="where approved replies are saved")
    p.add_argument("--json", action="store_true", help="print results as JSON")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = p.parse_args(argv)

    articles = load(args.kb)
    try:
        tickets = [t for t in load_tickets(args.tickets) if not args.only or t.id == args.only]
    except (OSError, TicketFileError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if not tickets:
        print("error: no tickets found", file=sys.stderr)
        return 2
    if not args.demo and client is None:
        client = anthropic.Anthropic()

    results, failed = [], 0
    for ticket in tickets:
        matches = search(articles, f"{ticket.subject} {ticket.body}")
        try:
            result = triage_offline(ticket, matches) if args.demo else triage_with_claude(client, ticket, matches, args.effort)
        except TriageError as e:
            print(f"Ticket {ticket.id}: {e}", file=sys.stderr)
            failed += 1
            continue
        except anthropic.APIStatusError as e:  # bad key, rate limit, server error: report and move on
            print(f"Ticket {ticket.id}: API error {e.status_code}: {e.message}", file=sys.stderr)
            failed += 1
            continue
        except anthropic.APIConnectionError:
            print(f"Ticket {ticket.id}: couldn't reach the Claude API", file=sys.stderr)
            failed += 1
            continue
        results.append(result)
        if not args.json:
            print(show(ticket, result))
            if args.review:
                print("  " + review(result, args.outbox, ask))
            print()
    if args.json:
        print(json.dumps([r.to_dict() for r in results], indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
