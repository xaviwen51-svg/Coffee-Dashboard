# Coffee Supply Chain Storyboard Dashboard

A modern Dash app built around one clean coffee import dataset and four interactive business stories:

1. Supplier concentration
2. Geographic sourcing footprint
3. Price, volume, and route behavior
4. Behavioral supplier segmentation

## Project structure

```text
coffee_story_dash/
├── app.py
├── requirements.txt
├── README.md
├── data/
│   └── clean_coffee.csv
└── assets/
    ├── styles.css
    ├── coffee_beans.jpg
    └── coffee_cups.jpg
```

## Setup in VS Code

1. Open the project folder in VS Code.
2. Create and activate a virtual environment.

### Windows PowerShell
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Windows Command Prompt
```cmd
python -m venv .venv
.\.venv\Scripts\activate.bat
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Run the app:
```bash
python app.py
```

5. Open the local URL shown in the terminal, usually:
```text
http://127.0.0.1:8050
```

## Notes

- The app uses `clean_coffee.csv` as the source of truth.
- Country-to-continent matching is handled with `country_converter`, plus a few name fixes for Comtrade naming.
- All charts update from the filter panel on the left.
- The UI is styled with a brown coffee palette and themed imagery in the assets folder.

## Suggested presentation flow

Start with Story 1 to establish concentration risk, then move to Story 2 for spatial context, Story 3 for value-volume behavior, and Story 4 for strategic segmentation.