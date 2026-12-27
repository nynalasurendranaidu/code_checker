import ast
import builtins
import difflib
import math
import re
from collections import Counter

K = 5  # length of each token group
CPP_EXT = {".cpp", ".cc", ".cxx", ".c", ".h", ".hpp"}

# Names the student did not invent, so they are kept
PY_BUILTINS = set(dir(builtins))
PY_METHODS = {m for t in (list, dict, set, str, tuple) for m in dir(t)}

CPP_KEEP = set("""int long short char float double bool void auto const static unsigned signed
if else for while do switch case break continue return default struct class public private
protected new delete sizeof template typename try catch throw true false nullptr
cin cout endl vector string map set unordered_map unordered_set stack queue pair sort
push_back pop_back push pop size begin end find insert erase max min swap printf scanf""".split())


def python_tokens(source):
    """Walk the syntax tree and return [(label, line)]."""
    out = []

    def visit(node, line):
        line = getattr(node, "lineno", line)
        if isinstance(node, (ast.expr_context, ast.Import, ast.ImportFrom)):
            return
        if (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)):
            return  # docstring
        label = type(node).__name__
        if isinstance(node, ast.Name) and node.id in PY_BUILTINS:
            label += ":" + node.id
        elif isinstance(node, ast.Attribute) and node.attr in PY_METHODS:
            label += ":" + node.attr
        elif isinstance(node, ast.Constant):
            label += ":" + type(node.value).__name__
        out.append((label, line))
        for child in ast.iter_child_nodes(node):
            visit(child, line)

    visit(ast.parse(source), 1)
    return out


CPP_RE = re.compile(r"""
    (?P<skip>//[^\n]*|/\*.*?\*/|^[ \t]*\#[^\n]*|\busing\s+namespace\s+\w+\s*;|\bstd\s*::)
  | (?P<str>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')
  | (?P<num>\b\d[\w.]*)
  | (?P<id>[A-Za-z_]\w*)
  | (?P<op><<=|>>=|\+\+|--|->|::|<<|>>|<=|>=|==|!=|&&|\|\||[-+*/%&|^]=|[^\s])
""", re.S | re.M | re.X)


def cpp_tokens(source):
    """Split C++ code into tokens, hiding names, numbers and strings."""
    out = []
    for m in CPP_RE.finditer(source):
        kind, text = m.lastgroup, m.group()
        if kind == "skip":
            continue
        if kind == "str":
            text = "STR"
        elif kind == "num":
            text = "NUM"
        elif kind == "id" and text not in CPP_KEEP:
            text = "ID"
        out.append((text, source.count("\n", 0, m.start()) + 1))
    return out


def ngrams(tokens):
    labels = [t for t, _ in tokens]
    return [" ".join(labels[i:i + K]) for i in range(len(labels) - K + 1)]


def similarity(a, b, ignore=frozenset()):
    """Return (score, cosine, containment), each from 0 to 1."""
    ga = [g for g in ngrams(a) if g not in ignore]
    gb = [g for g in ngrams(b) if g not in ignore]
    if not ga or not gb:
        return 0.0, 0.0, 0.0
    ca, cb = Counter(ga), Counter(gb)
    dot = sum(ca[g] * cb[g] for g in ca)
    norm = math.sqrt(sum(v * v for v in ca.values()) * sum(v * v for v in cb.values()))
    cos = dot / norm
    sa, sb = set(ga), set(gb)
    cont = len(sa & sb) / min(len(sa), len(sb))
    return (cos + cont) / 2, cos, cont


def matching_lines(a, b, min_tokens=12):
    sm = difflib.SequenceMatcher(None, [t for t, _ in a], [t for t, _ in b], autojunk=False)
    for i, j, n in sm.get_matching_blocks():
        if n >= min_tokens:
            la = [line for _, line in a[i:i + n]]
            lb = [line for _, line in b[j:j + n]]
            yield f"lines {min(la)}-{max(la)}"