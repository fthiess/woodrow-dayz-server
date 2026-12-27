# woodrow-dayz-server

Builds and configures Woodrow's DayZ server. **Start with `HANDOVER.md`** for the current state and known traps. Read `README.md` for how it works, and `DECISIONS-INDEX.md` before changing the design.

- Follow the `dev-workflow` skill (https://github.com/fthiess/claude-skills): plan, approval, branch, pull request.
- This repo is public. No personal names, and nothing about other machines or projects. Mods' files stay out too (D31).
- Never change the server by hand. Change this repo and deploy it.
- Never run `terraform apply` or `terraform destroy` without the owner's explicit go-ahead on the plan output.
- Never remove `prevent_destroy` from the data disk. It holds the world and all recordings.
- The owner types the Steam password and Guard code. Never ask for them or store them.
- Keep player names, Steam IDs and recordings out of git, commit messages and pull requests.
- Changing `user-data` in Terraform does nothing until the VM is rebuilt.
- When a mod or a gameplay setting changes, update `SERVER-GUIDE-FOR-PLAYERS.md` in the same change.
- Tests: `cd server && python -m unittest discover tests`. Lint: `ruff check .` and `ruff format .`.
