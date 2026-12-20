import os
import hashlib
import pandas as pd
from flask import Flask, render_template, request, send_file
from dotenv import load_dotenv
from supabase import create_client

app = Flask(__name__)
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")


supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


UPLOAD_FOLDER = "uploads"
def generate_hash(record):
    record_string = str(record)
    return hashlib.sha256(record_string.encode()).hexdigest()
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/upload", methods=["POST"])
def upload():
    file = request.files["file"]

    if file.filename == "":
        return "No file selected"

    if not file.filename.endswith(".csv"):
        return "Please upload a CSV file"

    df = pd.read_csv(file)

    original_count = len(df)
    cleaned_df = df.drop_duplicates()
    duplicate_count = original_count - len(cleaned_df)

    output_path = os.path.join(
        UPLOAD_FOLDER, "cleaned_data.csv"
    )
    cleaned_df.to_csv(output_path, index=False)

    for _, row in cleaned_df.iterrows():
        record = row.to_dict()
        record_hash = generate_hash(record)

        supabase.table("deduplicated_records").upsert(
            {
                "record_hash": record_hash,
                "record_data": record
            },
            on_conflict="record_hash"
        ).execute()

    return render_template(
        "result.html",
        original=original_count,
        duplicates=duplicate_count,
        unique=len(cleaned_df)
    )
@app.route("/download")
def download():
    return send_file(
        "uploads/cleaned_data.csv",
        as_attachment=True
    )
if __name__ == "__main__":
    app.run(debug=True)
