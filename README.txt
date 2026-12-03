CAMPUSFIND - LOCAL DEVELOPMENT PROTOTYPE

1. Open this folder in Visual Studio Code.
2. Open Terminal > New Terminal.
3. Install the required packages:
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
4. Start the application:
   .\.venv\Scripts\python.exe app.py
5. Open this address in your browser:
   http://127.0.0.1:5000

The SQLite database is created automatically as campusfind.db.
Uploaded images are stored in static/uploads.

CURRENT MATCHING IMPLEMENTATION:
This starter prototype combines category, colour and location matches with a basic average-image-colour comparison. It is a transparent baseline, not a pretrained deep-learning image embedding model. The synopsis describes a pretrained vision feature extractor; that component should be added and tested as a separate next development stage before claiming the full AI-image-embedding method is implemented.

DEVELOPMENT NOTE:
This is a local student prototype. Before public deployment, add authentication, stronger privacy controls, CSRF protection, secure contact handling, and a production secret key.
