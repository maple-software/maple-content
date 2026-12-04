import codecs
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

from ruamel.yaml import YAML
from ruamel.yaml.nodes import MappingNode, ScalarNode
from ruamel.yaml.tokens import AliasToken, BlockMappingStartToken, FlowMappingStartToken, ScalarToken


def git(*args):
    return subprocess.check_output(["git", *args])


def flagged_header(fields, newline):
    yaml = YAML()
    mapping = yaml.compose(fields)
    flag = "outdated_translation: true"
    if mapping is None:
        return fields + flag + newline
    if not isinstance(mapping, MappingNode):
        raise ValueError("Expected a mapping in the wiki front matter")

    tokens = yaml.scan(fields)
    opening = next(t for t in tokens if isinstance(t, (BlockMappingStartToken, FlowMappingStartToken)))
    for key, value in mapping.value:
        if key.value != "outdated_translation":
            continue
        if not isinstance(value, ScalarNode):
            raise ValueError("Expected a boolean for outdated_translation")
        if value.value.strip().lower() == "true":
            return fields
        if value.start_mark.index == value.end_mark.index:
            pos = value.start_mark.index
            return fields[:pos] + " true" + fields[pos:]
        token = next(t for t in tokens if t.start_mark.index >= key.end_mark.index
                     and isinstance(t, (ScalarToken, AliasToken)))
        start, end = token.start_mark.index, token.end_mark.index
        tail = fields[end:]
        if fields[start:end].endswith("\n"):
            tail = newline + tail
        return fields[:start] + "true" + tail

    if mapping.flow_style:
        pos = opening.end_mark.index
        return fields[:pos] + flag + (", " if mapping.value else "") + fields[pos:]
    return fields + " " * opening.start_mark.column + flag + newline


def mark_outdated(path):
    original = path.read_bytes()
    text = original.decode("utf-8-sig")
    newline = "\r\n" if text.partition("\n")[0].endswith("\r") else "\n"
    header = re.match(r"\A---[ \t]*\r?\n(.*?)^(?:---|\.\.\.)[ \t]*(?=\r?$)", text, re.MULTILINE | re.DOTALL)
    if header:
        fields = flagged_header(header[1], newline)
        if fields == header[1]:
            return
        text = text[:header.start(1)] + fields + text[header.end(1):]
    else:
        text = newline.join(["---", "outdated_translation: true", "---", "", text])
    encoding = "utf-8-sig" if original.startswith(codecs.BOM_UTF8) else "utf-8"
    path.write_bytes(text.encode(encoding))
    print(f"Marked {path.as_posix()}")


def mark_translations(before, after):
    names = git("diff", "--name-only", "--no-renames", "-z", before, after, "--", "wiki")
    changed = {PurePosixPath(os.fsdecode(name)) for name in names.split(b"\0") if name}
    sections = {path.parent for path in changed if path.name == "en.md"}
    tracked = set()
    for entry in git("ls-files", "--stage", "-z", "--", "wiki").split(b"\0"):
        if entry.startswith((b"100644 ", b"100755 ")):
            tracked.add(PurePosixPath(os.fsdecode(entry.split(b"\t", 1)[1])))

    for path in sorted(tracked):
        if path.parent not in sections or path in changed or path.parent / "en.md" not in tracked:
            continue
        if not re.fullmatch(r"[a-z]{2,3}(?:-[A-Za-z0-9]{1,8})*\.md", path.name) or "img" in path.parts:
            continue
        if git("log", "-1", "--first-parent", "--format=%H", f"{after}..HEAD", "--", path.as_posix()).strip():
            continue
        mark_outdated(Path(path))


if __name__ == "__main__":
    mark_translations(*sys.argv[1:])
