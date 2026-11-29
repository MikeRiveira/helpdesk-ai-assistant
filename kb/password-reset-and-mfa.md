---
id: KB-001
title: Password reset and MFA problems
tags: password, locked out, reset, mfa, authenticator, sign in, login, new phone, code
---
1. Confirm identity: call the employee back at the number in the HR system, or verify in person with the store GM. Never reset from an email request alone.
2. Self-service first: send them to the password reset page (SSPR). Most lockouts clear in 15 minutes on their own.
3. New phone: remove the old authenticator method in Entra ID, then have them register the new phone at the security info page while you are on the call.
4. Repeated MFA prompts they did not start: do NOT tell them to approve. Treat it as a possible account takeover and escalate to the security playbook.
5. Note the ticket with what you verified and how.
