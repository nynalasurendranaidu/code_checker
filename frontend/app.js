const $ = (id) => document.getElementById(id);
let chosen = [];   // files waiting to be compared
let data = null;   // last answer from the server

function add(parent, tag, text = "", cls = "") {
  const el = document.createElement(tag);
  el.textContent = text;   // textContent: uploaded code is never run as HTML
  el.className = cls;
  return parent.appendChild(el);
}

function clearResults() {
  data = null;
  $("results").replaceChildren();
  $("compare").replaceChildren();
}

function listFiles() {
  $("chosen").replaceChildren();
  chosen.forEach((file, i) => {
    const button = add(add($("chosen"), "li"), "button", `${file.name}  ×`);
    button.type = "button";
    button.setAttribute("aria-label", `Remove ${file.name}`);
    button.onclick = () => { chosen.splice(i, 1); listFiles(); };
  });
  $("run").disabled = chosen.length < 2;
  $("status").textContent = chosen.length < 2 ? "Add at least two files to compare." : `${chosen.length} files ready.`;
  clearResults();
}

function addFiles(files) {
  chosen.push(...files);
  listFiles();
}

$("files").onchange = (e) => { addFiles(e.target.files); e.target.value = ""; };
$("drop").ondragover = (e) => { e.preventDefault(); $("drop").classList.add("over"); };
$("drop").ondragleave = () => $("drop").classList.remove("over");
$("drop").ondrop = (e) => {
  e.preventDefault();
  $("drop").classList.remove("over");
  addFiles(e.dataTransfer.files);
};

function show(pair) {
  $("compare").replaceChildren();
  [pair.a, pair.b].forEach((name, side) => {
    const hits = new Set();
    for (const match of pair.matches) {
      const [from, to] = match.split("<->")[side].match(/\d+/g).map(Number);
      for (let n = from; n <= to; n++) hits.add(n);
    }
    const box = add($("compare"), "div");
    add(box, "h2", name);
    const pre = add(box, "pre");
    pre.tabIndex = 0;
    data.sources[name].split(/\r?\n/).forEach((line, i) =>
      add(pre, "span", `${String(i + 1).padStart(3)}  ${line}`, hits.has(i + 1) ? "hit" : ""));
  });
  $("compare").scrollIntoView({ block: "nearest" });
}

function render() {
  $("results").replaceChildren();
  $("compare").replaceChildren();
  if (!data) return;
  for (const pair of data.pairs) {
    const percent = pair.score * 100;
    const flagged = percent >= Number($("threshold").value);
    const button = add(add($("results"), "li"), "button", "", flagged ? "pair flag" : "pair");
    button.type = "button";
    add(button, "span", `${pair.a} and ${pair.b}`);
    add(button, "strong", `${percent.toFixed(1)}%${flagged ? " review" : ""}`);
    const meter = add(button, "meter");
    meter.max = 100;
    meter.value = percent;
    button.onclick = () => {
      document.querySelectorAll(".pair").forEach((p) => p.setAttribute("aria-pressed", p === button));
      show(pair);
    };
  }
}

$("threshold").oninput = () => { $("value").textContent = $("threshold").value; render(); };

$("form").onsubmit = async (event) => {
  event.preventDefault();
  const body = new FormData($("form"));   // includes the starter file
  chosen.forEach((file) => body.append("files", file));
  clearResults();
  $("run").disabled = true;
  $("status").textContent = "Comparing…";
  try {
    const response = await fetch("/api/check", { method: "POST", body });
    if (!response.ok) throw new Error(response.status === 413 ? "Files are over 5 MB in total." : `Server error ${response.status}.`);
    data = await response.json();
    const summary = data.pairs.length ? "Select a pair to see the matching lines." : "No two readable files share a language.";
    $("status").textContent = [...data.warnings, summary].join(" ");
    render();
  } catch (error) {
    $("status").textContent = `Could not compare. ${error.message}`;
  } finally {
    $("run").disabled = chosen.length < 2;
  }
};
