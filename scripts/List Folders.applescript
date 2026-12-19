-- List Folders (read-only)
-- Returns every folder in the account with its full path and note count.
property accountName : "iCloud"

set rows to {}
tell application "Notes"
	repeat with f in (folders of account accountName)
		set fObj to contents of f
		set p to name of fObj as text
		set c to container of fObj
		repeat while class of c is folder
			set p to (name of c as text) & "/" & p
			set c to container of c
		end repeat
		set end of rows to p & tab & (count of notes of fObj) & tab & (count of folders of fObj)
	end repeat
end tell
set AppleScript's text item delimiters to linefeed
set r to rows as text
set AppleScript's text item delimiters to ""
return r
