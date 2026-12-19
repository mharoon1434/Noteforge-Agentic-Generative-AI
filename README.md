# NoteForge Agentic and Generative AI

An AI study assistant that turns board photographs, lecture audio and documents (PDF, DOCX, TXT) into structured study notes, flashcards and exam revision sheets using Google Gemini. Built with Python and Streamlit.

## Features

- **Lecture Studio:** Generate notes from board photos, lecture audio, documents, or any combination of them.
- **Live progress:** Watch the notes being written in real time, with a progress bar for each step.
- **Preview and edit:** Review the generated notes, edit them, then save.
- **Flashcards and revision sheets:** Create study material from your saved notes.
- **Subjects and lectures:** Organise notes by subject and lecture, and edit or delete lectures at any time.
- **PDF export:** Download notes, flashcards and revision sheets as PDF.
- **Urdu support:** Notes can be generated in Urdu or English.

## Requirements

- Python 3.11 or 3.12
- A free Google Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey)

## Local setup

1. **Clone the repository**

   ```bash
   git clone https://github.com/YOUR-USERNAME/noteforge-agentic-generative-ai.git
   cd noteforge-agentic-generative-ai
   ```

2. **Create and activate a virtual environment** (recommended)

   ```bash
   python -m venv venv
   ```

   - Windows: `venv\Scripts\activate`
   - macOS / Linux: `source venv/bin/activate`

3. **Install the dependencies**

   ```bash
   pip install -r requirements.txt
   ```

4. **Create a `.env` file** in the project folder with your API key:

   ```env
   GEMINI_API_KEY=your-api-key-here
   GEMINI_MODEL=gemini-2.5-flash
   ```

   > Never commit the `.env` file. It is already listed in `.gitignore`.

5. **Run the app**

   ```bash
   streamlit run app.py
   ```

   Open http://localhost:8501 in your browser, create an account, and start.

## Deploying on Streamlit Community Cloud (free)

1. Push this repository to GitHub (keep it public).
2. Sign in at [share.streamlit.io](https://share.streamlit.io) with GitHub.
3. Click **Create app**, select this repository, branch `main`, and main file `app.py`.
4. Under **Advanced settings → Secrets**, add:

   ```toml
   GEMINI_API_KEY = "your-api-key-here"
   GEMINI_MODEL = "gemini-2.5-flash"
   ```

5. Click **Deploy**. Your app gets a public link like `https://your-app-name.streamlit.app`.

## Project structure

```
noteforge-agentic-generative-ai/
├── app.py              # Main Streamlit application
├── requirements.txt    # Python dependencies
├── .gitignore          # Files excluded from Git (.env, data/)
└── README.md           # This file
```

## Configuration

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `GEMINI_API_KEY` | Yes | none | Google Gemini API key |
| `GEMINI_MODEL` | No | `gemini-2.5-flash` | Gemini model to use |
| `URDU_FONT_PATH` | No | none | Path to a TTF font for Urdu in PDF exports |

## Troubleshooting

- **"API key not set"**: Check that `.env` (local) or Secrets (cloud) contains `GEMINI_API_KEY`, then restart the app.
- **"Gemini is busy right now"**: Google's service is temporarily overloaded. Wait a minute and press **Try again**.
- **`ModuleNotFoundError`**: Run `pip install -r requirements.txt` again inside your virtual environment.
- **Data disappeared on the cloud**: Free hosting resets stored data on restart. This is expected for a demo.

## Notes

- The database and uploaded files are stored in a local `data/` folder, which is not committed to Git.
- Anyone with the public link can use the app, so avoid entering personal data.

## License

Add a license here if you plan to share the project publicly (for example MIT).
