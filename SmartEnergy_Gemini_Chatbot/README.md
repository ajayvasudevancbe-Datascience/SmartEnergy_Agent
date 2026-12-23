# SmartEnergy AI Chatbot

A Streamlit chatbot that answers questions using the `energy_readings` table in the supplied SQLite database and Google Gemini.

## Features
- Streamlit chat interface and chat history
- General questions answered by Gemini
- Gemini converts natural-language questions into read-only SQLite SELECT queries
- Results are summarized in simple English
- Dashboard metrics and suggested questions
- SQLite opened in read-only mode; only the `energy_readings` table is allowed

## 1. Project files
- `app.py` — chatbot application
- `energy_monitoring.db` — your SQLite database
- `requirements.txt` — Python dependencies
- `.env.example` — API-key template

## 2. Setup on Windows

Open Command Prompt or the VS Code terminal in this folder:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## 3. Add your Gemini API key

1. Open https://aistudio.google.com/app/apikey
2. Create or copy your Gemini API key.
3. Copy `.env.example` and rename the copy to `.env`.
4. Open `.env` and replace the placeholder:

```env
GEMINI_API_KEY=YOUR_REAL_GEMINI_API_KEY
GEMINI_MODEL=gemini-3.5-flash-lite
```

You can alternatively paste the key into the password field in the app sidebar. Never commit `.env` or share your key.

## 4. Run the chatbot

```bash
streamlit run app.py
```

Streamlit will show a local URL, usually http://localhost:8501.

## 5. Deploy on Streamlit Community Cloud

1. Push this project to a GitHub repository.
2. In Streamlit Community Cloud, create an app from that repository and set the main file to `app.py`.
3. In the app settings, add secrets:

```toml
GEMINI_API_KEY = "your-new-gemini-api-key"
GEMINI_MODEL = "gemini-3.5-flash-lite"
```

The app reads secrets from Streamlit Community Cloud and environment variables locally. Never commit `.env` or `.streamlit/secrets.toml`. The included SQLite database will be part of the repository, so verify its contents are safe to publish before using a public repository.

## Example questions
- Which building has the highest energy consumption?
- What is the total electricity cost?
- Which appliance consumes the most energy?
- Show all abnormal energy readings.
- Compare energy consumption across buildings.

## Notes
The chatbot can answer only questions supported by the columns in `energy_readings`. Generated SQL is used internally and is not shown in the chat. The app blocks non-SELECT statements and opens the database in read-only mode.
