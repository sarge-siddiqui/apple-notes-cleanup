-- Apply Plan
-- Carries out the changes listed in plan.txt (made by analyse.py).
--
-- plan.txt has one action per line, tab separated:
--   M <note id> <modified date> <folder path>   move the note to that folder
--   B <note id> <modified date>                 replace a text-only note's content with bodies/<n>.html
--   D <note id> <modified date>                 delete the note (it goes to Recently Deleted for 30 days)
--
-- Safety checks, applied to every line:
--   * the note is skipped if it was edited after the export (modified date differs; "-" skips this check)
--   * a B line is skipped if the note now has attachments, because replacing a note's
--     content through AppleScript removes its attachments
--   * anything that fails is skipped and written to log.txt
--
-- Tip: copy a few lines into plan_test.txt and set planName to "plan_test.txt" for a dry run first.
property workFolder : "notes-cleanup"
property planName : "plan.txt"
property accountName : "iCloud"

set base to (POSIX path of (path to home folder)) & workFolder & "/"
set planText to read (POSIX file (base & planName)) as «class utf8»
set AppleScript's text item delimiters to linefeed
set planLines to text items of planText
set AppleScript's text item delimiters to ""
set logLines to {}
set nMoved to 0
set nFixed to 0
set nDeleted to 0
set nSkipped to 0

-- folder lookup by full path, e.g. "Work/Customers"
set fPaths to {}
set fObjs to {}
tell application "Notes"
	repeat with f in (folders of account accountName)
		set fObj to contents of f
		set p to name of fObj as text
		set c to container of fObj
		repeat while class of c is folder
			set p to (name of c as text) & "/" & p
			set c to container of c
		end repeat
		set end of fPaths to p
		set end of fObjs to fObj
	end repeat
end tell

repeat with ln in planLines
	set ln to ln as text
	if ln is not "" then
		set AppleScript's text item delimiters to tab
		set parts to text items of ln
		set AppleScript's text item delimiters to ""
		set act to item 1 of parts
		set nid to item 2 of parts
		set expMod to item 3 of parts
		try
			tell application "Notes"
				set n to note id nid
				set curMod to (modification date of n) as «class isot» as string
				set attCount to count of attachments of n
			end tell
			if expMod is not "-" and curMod is not expMod then
				set end of logLines to "SKIP changed since export: " & ln
				set nSkipped to nSkipped + 1
			else if act is "M" then
				set target to item 4 of parts
				set k to 0
				repeat with i from 1 to count of fPaths
					if item i of fPaths is target then set k to i
				end repeat
				if k is 0 then
					set end of logLines to "SKIP folder not found: " & ln
					set nSkipped to nSkipped + 1
				else
					tell application "Notes" to move n to (item k of fObjs)
					set nMoved to nMoved + 1
				end if
			else if act is "B" then
				if attCount > 0 then
					set end of logLines to "SKIP has attachments: " & ln
					set nSkipped to nSkipped + 1
				else
					set bodyFile to item 4 of parts
					set newBody to read (POSIX file (base & "bodies/" & bodyFile)) as «class utf8»
					tell application "Notes" to set body of n to newBody
					set nFixed to nFixed + 1
				end if
			else if act is "D" then
				tell application "Notes" to delete n
				set nDeleted to nDeleted + 1
			end if
		on error errMsg
			set end of logLines to "SKIP error: " & ln & " : " & errMsg
			set nSkipped to nSkipped + 1
		end try
	end if
end repeat

set AppleScript's text item delimiters to linefeed
set logText to (logLines as text)
set AppleScript's text item delimiters to ""
set fh to open for access (POSIX file (base & "log.txt")) with write permission
set eof of fh to 0
write logText to fh as «class utf8»
close access fh
return "Moved " & nMoved & ", reformatted " & nFixed & ", deleted " & nDeleted & ", skipped " & nSkipped & " (see log.txt)"
