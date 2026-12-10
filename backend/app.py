import json
import re
import uuid
from pathlib import Path

import ollama

from flask import Flask, request, jsonify
from werkzeug.utils import secure_filename

from extract import extract_text
from summarizer import summarize_documents
from summary_export import word_export


app = Flask(__name__)

app.register_blueprint(word_export)


BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app.config["UPLOAD_FOLDER"] = str(UPLOAD_DIR)
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024


MAX_FILE_SIZE = 25 * 1024 * 1024
MAX_FILES = 20

ALLOWED_EXTENSIONS = {
    "pdf",
    "docx",
    "xlsx",
    "csv",
    "pptx",
    "txt",
    "md",
    "html",
    "jpg",
    "jpeg",
    "png"
}

ALLOWED_SUMMARY_LEVELS = {20, 40, 60}

DEFAULT_SUMMARY_LEVEL = 40


def allowed_file(filename):

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_EXTENSIONS
    )


def valid_job_id(job_id):

    return bool(
        re.fullmatch(r"[a-f0-9]{32}", job_id)
    )


def load_job(job_id):

    job_path = UPLOAD_DIR / job_id / "job.json"

    if not job_path.is_file():
        return None

    return json.loads(
        job_path.read_text(encoding="utf-8")
    )


@app.errorhandler(413)
def request_too_large(error):

    return jsonify({
        "error": (
            "A feltöltött fájlok összesített mérete "
            "meghaladja a 100 MB-ot."
        )
    }), 413


# Dokumentumok feltöltése és szövegkinyerése

@app.post("/api/v1/jobs")
def create_job():

    files = request.files.getlist("files")

    # Kiválasztott összefoglalási részletesség

    try:

        summary_level = int(
            request.form.get(
                "summary_level",
                DEFAULT_SUMMARY_LEVEL
            )
        )

    except (ValueError, TypeError):

        return jsonify({
            "error": "Érvénytelen részletességi érték."
        }), 400

    if summary_level not in ALLOWED_SUMMARY_LEVELS:

        return jsonify({
            "error": (
                "Az összefoglaló részletessége "
                "20, 40 vagy 60 százalék lehet."
            )
        }), 400


    if not files:

        return jsonify({
            "error": "Nem érkezett feltöltött fájl."
        }), 400

    if len(files) > MAX_FILES:

        return jsonify({
            "error": (
                f"Egyszerre legfeljebb "
                f"{MAX_FILES} fájl tölthető fel."
            )
        }), 400


    job_id = uuid.uuid4().hex

    job_dir = UPLOAD_DIR / job_id
    text_dir = job_dir / "text"

    job_dir.mkdir(parents=True, exist_ok=True)
    text_dir.mkdir(parents=True, exist_ok=True)

    processed_files = []
    skipped_files = []


    for file in files:

        original_name = file.filename or ""

        if not original_name:
            continue

        if not allowed_file(original_name):

            skipped_files.append({
                "name": original_name,
                "reason": "Nem támogatott fájlformátum."
            })

            continue


        file.stream.seek(0, 2)
        file_size = file.stream.tell()
        file.stream.seek(0)

        if file_size > MAX_FILE_SIZE:

            skipped_files.append({
                "name": original_name,
                "reason": "A fájl meghaladja a 25 MB-ot."
            })

            continue


        safe_name = secure_filename(original_name)

        extension = original_name.rsplit(
            ".", 1
        )[1].lower()

        if not safe_name:

            safe_name = f"document.{extension}"


        stored_name = (
            f"{uuid.uuid4().hex}_{safe_name}"
        )

        file_path = job_dir / stored_name

        try:

            file.save(file_path)

            extracted_text = extract_text(file_path)

            if not extracted_text or not extracted_text.strip():

                raise ValueError(
                    "Nem sikerült szöveget kinyerni."
                )


            markdown_text = (
                f"# {original_name}\n\n"
                f"{extracted_text.strip()}"
            )

            text_filename = (
                f"{Path(stored_name).stem}.md"
            )

            text_path = text_dir / text_filename

            text_path.write_text(
                markdown_text,
                encoding="utf-8"
            )


            processed_files.append({
                "name": original_name,
                "stored": stored_name,
                "status": "ok",
                "chars": len(extracted_text),
                "text_file": text_filename
            })

        except Exception as error:

            app.logger.exception(
                "Szövegkinyerési hiba: %s",
                original_name
            )

            processed_files.append({
                "name": original_name,
                "stored": stored_name,
                "status": "error",
                "chars": 0,
                "error": str(error)
            })


    # Feldolgozási feladat adatainak mentése

    job = {
        "id": job_id,
        "summary_level": summary_level,
        "files": processed_files,
        "skipped": skipped_files
    }

    job_path = job_dir / "job.json"

    job_path.write_text(
        json.dumps(
            job,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    return jsonify(job), 201


# Kinyert szövegek lekérése

@app.get("/api/v1/jobs/<job_id>/text")
def get_job_text(job_id):

    if not valid_job_id(job_id):

        return jsonify({
            "error": "Érvénytelen azonosító."
        }), 400


    job = load_job(job_id)

    if job is None:

        return jsonify({
            "error": "A feldolgozási feladat nem található."
        }), 404


    text_dir = UPLOAD_DIR / job_id / "text"

    documents = []

    for item in job.get("files", []):

        if item.get("status") != "ok":
            continue

        text_filename = item.get(
            "text_file",
            f"{Path(item['stored']).stem}.md"
        )

        text_path = text_dir / text_filename

        if not text_path.is_file():
            continue

        text = text_path.read_text(
            encoding="utf-8"
        )

        documents.append({
            "name": item["name"],
            "text": text
        })


    if request.args.get("format") == "text":

        full_text = "\n\n".join(
            document["text"]
            for document in documents
        )

        return app.response_class(
            full_text,
            mimetype="text/plain"
        )


    return jsonify({
        "id": job_id,
        "files": documents
    })


# Összefoglaló elkészítése

@app.post("/api/v1/jobs/<job_id>/summary")
def create_summary(job_id):

    if not valid_job_id(job_id):

        return jsonify({
            "error": "Érvénytelen azonosító."
        }), 400


    job = load_job(job_id)

    if job is None:

        return jsonify({
            "error": "A feldolgozási feladat nem található."
        }), 404


    job_dir = UPLOAD_DIR / job_id
    text_dir = job_dir / "text"

    # Korábban kiválasztott részletesség

    summary_level = job.get(
        "summary_level",
        DEFAULT_SUMMARY_LEVEL
    )

    if summary_level not in ALLOWED_SUMMARY_LEVELS:

        return jsonify({
            "error": "Érvénytelen összefoglalási részletesség."
        }), 400


    documents = []

    for item in job.get("files", []):

        if item.get("status") != "ok":
            continue


        text_filename = item.get(
            "text_file",
            f"{Path(item['stored']).stem}.md"
        )

        text_path = text_dir / text_filename

        if not text_path.is_file():
            continue

        text = text_path.read_text(
            encoding="utf-8"
        ).strip()

        if not text:
            continue

        documents.append({
            "name": item["name"],
            "text": text
        })


    if not documents:

        return jsonify({
            "error": "Nincs összefoglalható dokumentum."
        }), 400


    try:

        print(
            f"\nKiválasztott részletesség: "
            f"{summary_level}%",
            flush=True
        )

        summary = summarize_documents(
            documents,
            summary_level=summary_level
        )

        summary_path = job_dir / "summary.md"

        summary_path.write_text(
            summary,
            encoding="utf-8"
        )

        return jsonify({
            "id": job_id,
            "summary_level": summary_level,
            "summary": summary
        })


    except ConnectionError:

        return jsonify({
            "error": (
                "Az Ollama szolgáltatás "
                "nem érhető el."
            )
        }), 503


    except ollama.ResponseError as error:

        app.logger.exception(
            "Ollama feldolgozási hiba."
        )

        return jsonify({
            "error": str(error)
        }), 502


    except Exception as error:

        app.logger.exception(
            "Összefoglalási hiba."
        )

        return jsonify({
            "error": str(error)
        }), 500


if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )