# apple-notes-cleanup

AppleScript and Python tools for cleaning up a large Apple Notes library on a Mac: finding duplicates, deleting empty notes, fixing Markdown that came in from Notion, stripping Evernote import metadata, and moving notes between folders.

I wrote these to sort out roughly 3,500 notes that had piled up over a decade of Evernote and Notion imports. Everything works in three steps: export (read-only), analyse and review the plan, then apply. Nothing in Notes changes until you run the last step.

## What's in here

| File | What it does |
| --- | --- |
| `scripts/1 Export Notes.applescript` | Read-only. Exports every note (folder path, title, dates, attachment count, HTML) to `~/notes-cleanup/notes_export.txt`. |
| `scripts/2 analyse.py` | Reads the export and writes `report.txt`, `plan.txt`, `bodies/` and `queue.txt`. Changes nothing in Notes. |
| `scripts/3 Apply Plan.applescript` | Moves, reformats and deletes notes as listed in `plan.txt`, with safety checks. |
| `scripts/4 Show Next Note Containing.applescript` | Opens the next note in `queue.txt` that still contains a given text, so you can fix it by hand. |
| `scripts/List Folders.applescript` | Read-only. Lists every folder with its note count. |

## How to use it

1. Open `1 Export Notes.applescript` in Script Editor and run it. A few thousand notes take around 30 to 40 minutes. macOS will ask once to let Script Editor control Notes.
2. Run the analysis:
   ```sh
   python3 "scripts/2 analyse.py"
   ```
   Read `~/notes-cleanup/report.txt` and look over `plan.txt`. Delete any line you don't want.
3. Try a dry run first: copy a few lines of `plan.txt` into `plan_test.txt`, set `planName` to `"plan_test.txt"` at the top of `3 Apply Plan.applescript`, and run it. Check those notes in Notes.
4. Set `planName` back to `"plan.txt"` and run the full plan.
5. For notes listed in `queue.txt` (notes with attachments that still carry Evernote metadata), run `4 Show Next Note Containing` repeatedly and remove the footer by hand in each note it opens.

### Options for the analysis

```
--dir PATH         work folder (default ~/notes-cleanup)
--threshold 0.95   how similar two notes must be to count as duplicates
--no-dupes         don't plan duplicate deletion
--no-empty         don't plan deletion of empty notes
--no-format        don't plan any reformatting
--moves FILE       TSV of "<note id><TAB><folder path>" to move notes
```

## How duplicates are chosen

Notes are grouped by their opening text and then compared in full, ignoring whitespace and any Evernote metadata. Two notes count as duplicates when their text is at least 95% the same and their lengths are within 15% of each other. The copy kept is the one with the most attachments, then the longest, then the oldest. A note with attachments but very little text is never treated as a duplicate, because its text alone doesn't say enough about it.

## Things worth knowing before you run it

- **Rewriting a note through AppleScript removes its attachments.** Setting a note's body drops every picture and file in it. The apply script will only reformat notes with no attachments, and it checks again right before each edit. Notes with attachments are put in `queue.txt` for fixing by hand.
- **Reformatted notes get a new "last edited" date.** In the Date Edited sort they'll all show up under Today. View > Sort By > Date Created keeps the original order.
- **Deleted notes go to Recently Deleted** and stay there for 30 days.
- **Notes edited after the export are skipped.** Each plan line carries the note's modified date from the export, and the apply script leaves the note alone if that date has changed.
- The scripts assume the account is called `iCloud`. Change `accountName` at the top of each script if yours isn't.
- Tested on macOS with an iCloud Notes account. Locked notes can't be read by AppleScript and are left alone.

## Licence

MIT. See [LICENSE](LICENSE).
