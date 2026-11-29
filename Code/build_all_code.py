import io
import os
import tokenize

CODE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(CODE, "..", "all_code_nocomments.txt")

FILES = [
    "Models/Include/Attraction.h",
    "Models/Include/City.h",
    "Models/Include/Lane.h",
    "Models/Include/Museum.h",
    "Models/Include/PathStep.h",
    "Models/Include/Route.h",
    "Models/Include/Tourist.h",
    "Models/Include/TouristDestination.h",
    "Models/Include/TravelPlan.h",
    "Models/Src/Attraction.cpp",
    "Models/Src/City.cpp",
    "Models/Src/Lane.cpp",
    "Models/Src/Museum.cpp",
    "Models/Src/PathStep.cpp",
    "Models/Src/Route.cpp",
    "Models/Src/Tourist.cpp",
    "Models/Src/TouristDestination.cpp",
    "Models/Src/TravelPlan.cpp",
    "Controllers/Include/Algorithms.h",
    "Controllers/Include/TravelSystem.h",
    "Controllers/Src/Algorithms.cpp",
    "Controllers/Src/TravelSystem.cpp",
    "Controllers/Src/c_api.cpp",
    "View/app.py",
    "View/db_loader.py",
    "View/formatters.py",
    "View/lane_types.py",
    "View/main_window.py",
    "View/profile_page.py",
    "View/styles.py",
    "View/travel_client.py",
    "View/ui_config.py",
]


def strip_cpp_comments(text):
    out = []
    i = 0
    n = len(text)
    in_str = False
    in_char = False
    in_line_comment = False
    in_block_comment = False
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if in_line_comment:
            if c == "\n":
                in_line_comment = False
                out.append(c)
            i += 1
            continue
        if in_block_comment:
            if c == "*" and nxt == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
            continue
        if in_char:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == "'":
                in_char = False
            i += 1
            continue
        if c == "/" and nxt == "/":
            in_line_comment = True
            i += 2
            continue
        if c == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if c == '"':
            in_str = True
            out.append(c)
            i += 1
            continue
        if c == "'":
            in_char = True
            out.append(c)
            i += 1
            continue
        out.append(c)
        i += 1
    result = "".join(out)
    lines = [l.rstrip() for l in result.split("\n")]
    cleaned = [l for l in lines if l.strip() != ""]
    return "\n".join(cleaned)


def strip_python(text):
    src = io.StringIO(text)
    tokens = list(tokenize.generate_tokens(src.readline))
    lines = text.split("\n")
    keep = [True] * len(lines)
    doc_ranges = []
    for idx, tok in enumerate(tokens):
        if tok.type == tokenize.STRING and (tok.string.startswith('"""') or tok.string.startswith("'''")):
            start_row = tok.start[0]
            end_row = tok.end[0]
            doc_ranges.append((start_row, end_row))
            if start_row == end_row:
                row = start_row
                col = tok.start[1]
                if 1 <= row <= len(lines):
                    line = lines[row - 1]
                    lines[row - 1] = (line[:col] + line[tok.end[1]:]).rstrip()
    for sr, er in doc_ranges:
        if sr == er:
            continue
        for r in range(sr, er + 1):
            if 1 <= r <= len(lines):
                keep[r - 1] = False
    out_lines = []
    for tok in tokens:
        if tok.type == tokenize.COMMENT:
            row = tok.start[0]
            col = tok.start[1]
            if 1 <= row <= len(lines):
                line = lines[row - 1]
                lines[row - 1] = line[:col].rstrip()
            continue
    for i, line in enumerate(lines):
        if not keep[i]:
            continue
        if line.strip() == "":
            continue
        out_lines.append(line.rstrip())
    return "\n".join(out_lines)


def main():
    parts = []
    for rel in FILES:
        path = os.path.join(CODE, rel)
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        if rel.endswith(".py"):
            code = strip_python(text)
        else:
            code = strip_cpp_comments(text)
        sep = "=" * 80
        header = f"{sep}\nFILE: {rel}\n{sep}"
        parts.append(header + "\n" + code)
    full = "\n\n\n".join(parts) + "\n"
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(full)
    print(f"OK: {len(FILES)} files -> {os.path.normpath(OUT)} ({len(full)} chars, {full.count(chr(10))} lines)")


if __name__ == "__main__":
    main()
