-- Show Next Note Containing (changes nothing)
-- Opens, one at a time, the notes listed in queue.txt (one note id per line) that still contain searchText.
-- Use it to fix notes by hand that can't be edited by script, for example notes with
-- attachments: run it, fix the note it opens in Notes, run it again.
-- Progress is kept in queue_index.txt (delete that file or set it to 0 to start over).
property workFolder : "notes-cleanup"
property searchText : "Evernote Data"

set base to (POSIX path of (path to home folder)) & workFolder & "/"
set q to paragraphs of (read (POSIX file (base & "queue.txt")) as «class utf8»)
set idx to 0
try
	set idx to (read (POSIX file (base & "queue_index.txt"))) as integer
end try
set errs to ""
repeat
	set idx to idx + 1
	if idx > (count of q) then return "DONE. Errors: " & errs
	set nid to item idx of q
	if nid is not "" then
		try
			tell application "Notes"
				set n to note id nid
				if (plaintext of n) contains searchText then
					show n
					set t to name of n
					set a to count of attachments of n
					exit repeat
				end if
			end tell
		on error errMsg
			if (length of errs) < 400 then set errs to errs & nid & ": " & errMsg & "; "
		end try
	end if
end repeat
set fh to open for access (POSIX file (base & "queue_index.txt")) with write permission
set eof of fh to 0
write (idx as text) to fh
close access fh
return (idx as text) & "/" & (count of q) & " " & t & " (" & a & " attachments)"
