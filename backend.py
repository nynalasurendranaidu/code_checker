from itertools import combinations
from pathlib import Path

from flask import Flask, jsonify, request

from plagcheck import CPP_EXT, cpp_tokens, python_tokens, ngrams, similarity, matching_lines

app = Flask(__name__, static_folder="frontend", static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB per request


def read(upload):
    ext = Path(upload.filename).suffix.lower()
    if ext != ".py" and ext not in CPP_EXT:
        raise ValueError("not a Python or C++ file")
    source = upload.read().decode("utf-8", errors="replace")
    tokens = (python_tokens if ext == ".py" else cpp_tokens)(source)
    return {"py": ext == ".py", "source": source, "tokens": tokens}


@app.get("/")
def home():
    return app.send_static_file("index.html")


@app.post("/api/check")
def check():
    if len(request.files.getlist("files")) > 40:
        return jsonify(pairs=[], sources={}, warnings=["Upload 40 files or fewer."])

    docs, warnings = {}, []
    for f in request.files.getlist("files"):
        name = f.filename
        while name in docs:
            name = "copy of " + name
        try:
            docs[name] = read(f)
        except (SyntaxError, ValueError) as e:
            warnings.append(f"Skipped {f.filename}: {e}")

    ignore = frozenset()
    starter = request.files.get("starter")
    if starter and starter.filename:
        try:
            ignore = frozenset(ngrams(read(starter)["tokens"]))
        except (SyntaxError, ValueError) as e:
            warnings.append(f"Starter code not ignored: {e}")

    pairs = []
    for a, b in combinations(docs, 2):
        x, y = docs[a], docs[b]
        if x["py"] == y["py"]:
            pairs.append({"a": a, "b": b,
                          "score": similarity(x["tokens"], y["tokens"], ignore)[0],
                          "matches": list(matching_lines(x["tokens"], y["tokens"]))})
    pairs.sort(key=lambda p: p["score"], reverse=True)
    return jsonify(pairs=pairs, warnings=warnings,
                   sources={n: d["source"] for n, d in docs.items()})


if __name__ == "__main__":
    app.run(debug=False)