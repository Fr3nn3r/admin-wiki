# Admin wiki

Keep household paperwork in plain Markdown. Ask “What do we owe this month?” or “Where did we agree to that?” and follow the answer back to the original document. Use any text editor, Obsidian, or an AI assistant you trust.

**Keep personal records off the public repository.** Download [a ZIP](https://github.com/Fr3nn3r/admin-wiki/archive/refs/heads/main.zip), extract it somewhere private and work there. Never put real information in examples, issues or pull requests. Check who can access your backups, synced folders and AI conversations. Use a separate private folder for records that shouldn't be shared with everyone in the household.

## Try it in two minutes

Open the [fictional household index](examples/index.md). Follow **Bike locker → Agreement → Read the agreement**. The first page tells you what to do, the next summarizes the terms, and the last preserves the evidence. Double brackets like `[[moonwheel]]` refer to a page by filename.

With Python 3.10+ installed, open a terminal in the extracted folder and run the sample report. On Windows you can use `py` in place of `python3`.

```sh
python3 scripts/obligations.py --root examples --today 2030-01-03
```

The key receipt is due January 15. The agreement expires December 31. Neither date proves that the receipt was returned. If you ask “Did we send it?”, the answer is “No confirmation on file.”

## Start your own wiki

1. Open this folder in your editor. Create `index.md` and `log.md` beside this README. Leave the examples alone. You can also ask an assistant to do the setup with the prompt below.
2. Save one original in `sources/`. Give it a unique name like `2030-01-02-locker-src.pdf`. Keep the original unchanged.
3. Make a note in `wiki/references/` using the [agreement](examples/wiki/references/locker-agreement.md) as a model. Use the original filename without its extension in the source field. Omit valid-until if there is no expiry.
4. Create a [matter](examples/wiki/matters/bike-locker.md) for the ongoing topic and an [organization](examples/wiki/orgs/moonwheel.md) for the other party. Add both to your index. Record the change in your log.
5. Run `python3 scripts/obligations.py` from this folder. It reads your wiki only. Review problems and undated items too. The script won't catch missing entries or every formatting error. Put important dates in your calendar. Nothing runs automatically.

## Work with an assistant

Codex and Claude Code have matching instructions in this folder. For another assistant, provide [AGENTS.md](AGENTS.md) and only the material you want it to see. Review your provider's data policy before sharing documents.

> Set up an empty household wiki here. Ask who will use it and which topics belong here. Create the folders, index and log. Keep the demo separate. Don't sync or publish anything.

> Ingest the agreement I selected. Show me proposed deadlines and any unfamiliar names before editing.

> What is due or expiring in the next 60 days? Include overdue items, anything we're waiting for and missing dates. Cite each answer.

> Lint the wiki and list broken links, unsupported claims and stale tasks. Don't change files.

## Keep it useful

Use one checkbox per commitment under exactly `## Obligations`. Use `**owe** →` for your tasks and `**owed** ←` for something expected from someone else. Leave an unknown deadline undated. For a notice period, replace `due 2030-01-15` with `rule: 2030-12-31 less 3m`. For annual duties use `rule: yearly 12-31 · met: 2029-12-31` only when you can verify the last settled date. See the [calculator](scripts/obligations.py) for supported rules.

Keep an encrypted backup. The included Git ignore rules skip local records in a fresh checkout. They cannot protect tracked files, edited examples or files placed elsewhere. If collaborating, agree on who reviews changes and use a separate private workspace with restricted access.
