# Rento Desktop

Rento is an Arabic and English Windows app for property management, rent collection, and reporting. It uses Tkinter and SQLite.

## Available development history

| Edition | Source | Changes |
| --- | --- | --- |
| Original desktop version | history/original/rento.py | Core property and tenant records, contracts, payments, fiscal years, and report export. |
| 2.7 | history/2.7/rento.py | Collections dashboard, search and sorting, and clearer Arabic and English tables. |
| 3.0 | rento.py | Split login screen, horizontal navigation, two-column forms, report tabs, and property occupancy bars. |

These snapshots begin with the desktop source supplied for this project.

## Windows build

Install 64-bit Python with Tkinter. In PowerShell, from this directory:

```powershell
python -m pip install pyinstaller reportlab arabic-reshaper python-bidi pillow
python rento.py
python -m PyInstaller --onefile --windowed --name Rento-3.0 rento.py
```

The build produces dist/Rento-3.0.exe. Install tkcalendar before building if you want a date picker. The PDF exporter can use Windows Arabic-compatible fonts. To bundle Amiri, put amiri.ttf next to the script and add `--add-data "amiri.ttf:."` to the PyInstaller command.

## Database and 2027 opening balances

The program stores rpms.db next to the script or executable. Back up existing data before opening it with a newer version. A fresh database requires changing the initial admin password at the first login.

Create fiscal year 2027 with start date 2027-01-01. Select 2027 in Fiscal Years, choose Carry Forward, and check Opening Balance in Live Balances. Run Carry Forward again if you post a late 2026 payment. It recalculates the existing opening balances.

Set your own cloud project URL and publishable key in the cloud settings. The published source defaults leave these values blank. Keep real databases, logs, and credentials out of Git.

