-- Export Notes (read-only)
-- Writes every note in one Notes account to a text file so it can be analysed.
-- Nothing in Notes is changed.
--
-- Output: one record per note, separated by @@@NOTE@@@, fields separated by @@F@@:
--   note id, folder path, title, created, modified, attachment count, body HTML
--
-- Settings: change these two lines if needed.
property accountName : "iCloud"
property workFolder : "notes-cleanup" -- created in your home folder

set base to (POSIX path of (path to home folder)) & workFolder & "/"
do shell script "mkdir -p " & quoted form of base
set outPath to base & "notes_export.txt"
set fh to open for access (POSIX file outPath) with write permission
set eof of fh to 0
set total to 0
tell application "Notes" to set fList to folders of account accountName
repeat with f in fList
	tell application "Notes"
		set fObj to contents of f
		set fPath to name of fObj as text
		set c to container of fObj
		repeat while class of c is folder
			set fPath to (name of c as text) & "/" & fPath
			set c to container of c
		end repeat
	end tell
	if fPath is not "Recently Deleted" then
		tell application "Notes" to set nList to notes of fObj
		repeat with n in nList
			try
				tell application "Notes"
					set rec to "@@@NOTE@@@" & (id of n) & "@@F@@" & fPath & "@@F@@" & (name of n as text) & "@@F@@" & ((creation date of n) as «class isot» as string) & "@@F@@" & ((modification date of n) as «class isot» as string) & "@@F@@" & (count of attachments of n) & "@@F@@" & (body of n) & linefeed
				end tell
				write rec to fh as «class utf8»
				set total to total + 1
			end try
		end repeat
	end if
end repeat
close access fh
return "Exported " & total & " notes to " & outPath
