import json

from conftest import FakeClient, answer
from helpdesk.cli import main


def test_demo_mode_runs_all_samples(capsys):
    assert main(["--demo"]) == 0
    out = capsys.readouterr().out
    assert out.count("Ticket 41") == 6 and "ESCALATE: payment fraud risk" in out


def test_claude_mode_json(capsys):
    client = FakeClient(answer())
    assert main(["--only", "4101", "--json"], client=client) == 0
    (result,) = json.loads(capsys.readouterr().out)
    assert result["ticket_id"] == "4101" and result["source"] == "claude-opus-5-5"


def test_review_approve_and_edit(tmp_path, capsys):
    replies = iter(["e", "Hi Jordan, we're on it.", "."])
    client = FakeClient(answer())
    assert main(["--only", "4101", "--review", "--outbox", str(tmp_path)], client=client, ask=lambda _: next(replies)) == 0
    assert "Hi Jordan, we're on it." in (tmp_path / "4101.txt").read_text()
    assert "approved, saved to" in capsys.readouterr().out


def test_review_reject_saves_nothing(tmp_path):
    client = FakeClient(answer())
    main(["--only", "4101", "--review", "--outbox", str(tmp_path)], client=client, ask=lambda _: "r")
    assert not list(tmp_path.iterdir())


def test_errors_are_reported_and_exit_nonzero(capsys):
    client = FakeClient(answer(), stop_reason="refusal")
    assert main(["--only", "4101"], client=client) == 1
    assert "declined" in capsys.readouterr().err


def test_text_ticket_file(tmp_path, capsys):
    path = tmp_path / "t-77.txt"
    path.write_text("Subject: Outlook crashing\nOutlook closes every time I open it.\n")
    assert main([str(path), "--demo"]) == 0
    assert "Ticket t-77: Outlook crashing" in capsys.readouterr().out


def test_outbox_file_name_cannot_escape_the_folder(tmp_path):
    tickets = tmp_path / "t.json"
    tickets.write_text(json.dumps([{"id": "../../evil", "subject": "Printer jam", "body": "Paper stuck"}]))
    outbox = tmp_path / "outbox"
    assert main([str(tickets), "--demo", "--review", "--outbox", str(outbox)], ask=lambda _: "a") == 0
    assert [p.name for p in outbox.iterdir()] == ["evil.txt"]
    assert not (tmp_path.parent / "evil.txt").exists()


def test_bad_ticket_file_is_a_clean_error(tmp_path, capsys):
    tickets = tmp_path / "t.json"
    tickets.write_text(json.dumps([{"subject": "no id"}]))
    assert main([str(tickets), "--demo"]) == 2
    assert "needs at least an id and a subject" in capsys.readouterr().err
    tickets.write_text("not json")
    assert main([str(tickets), "--demo"]) == 2
