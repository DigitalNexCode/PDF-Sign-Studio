# PDF Sign Studio
Local-first PDF form filling and electronic signature app. No account, cloud storage, server database or API key.

## Run on Windows
1. Install Python 3.11 or newer (with launcher) from https://www.python.org/downloads/.
2. Extract this ZIP. Double-click `start-windows.bat`.
3. First run installs Python dependencies (internet required). Browser opens at http://127.0.0.1:8765/.
4. Keep terminal open; Ctrl+C stops server and clears in-memory documents.

Manual setup in PowerShell:
```
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe app.py
```
macOS/Linux: use `python3 -m venv .venv`, `.venv/bin/python -m pip install -r requirements.txt`, `.venv/bin/python app.py`.

## Usage
Open or drop a PDF (40 MB / 500 pages max). Click a fillable text field to type into it, or click a printed form line to add a text box there; you can also choose Text first. Text wraps to the box width and the box grows vertically; adjust font size, color, width and height in Properties. Click an existing text box to edit it in place; the Properties text field is also available. Use Eraser to place a white cover over page content, then resize it to fit. Choose Save in the header to store the PDF and current edits in this browser. Export also saves an editable local copy. Open Saved documents in the left panel to resume a saved document at its last page and zoom. Re-uploading the exact source or exported PDF recognizes and resumes its editable local copy. Signature: draw or upload your own image, then choose Save locally to keep it in this browser on this computer, or Use signature to place it. Initials are editable text (default OS); Date uses your device date; Check inserts a vector mark. Drag an item or its bottom-right handle to move or resize. Undo/redo, duplicate, delete and zoom are supported. Export saves a new PDF, preserving the original. Inspect the exported copy before sharing.

## Limits and privacy
- Direct editing for fillable PDF text fields plus visual text overlays for printed or scanned forms. The Eraser is a visual white cover, not secure redaction; existing static PDF text remains in the document data. The app does not perform OCR.
- Drawn/uploaded signatures are electronic signatures, not cryptographic certificate-backed signatures. Editing signed PDFs can invalidate existing signatures. Confirm acceptance with HR; sign only for yourself.
- PDFs are processed by a localhost server, with no external upload or analytics. Open documents remain in memory unless you choose Save; saved PDFs and edits, and signatures you choose to save, are stored in this browser on this computer. Inactive server documents expire after two hours and are reopened from the local browser copy when resumed. Exported copies go to your normal Downloads folder.
- Password-protected PDFs unsupported; standard Latin characters only. Original PDF actions and annotations may remain. Use trusted PDFs. 
- Localhost only. Public deployment requires authentication, access controls, encryption, retention policy, security review and rate limits. PyMuPDF is AGPL/commercial licensed; review licensing before public distribution or commercial hosting.
