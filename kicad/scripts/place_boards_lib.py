"""Helpers shared by the board scripts.

KiCad 10's pcbnew SWIG bindings (Python 3.15) corrupt their type table after
BOARD.Remove(); afterwards every container returns a raw SwigPyObject. Removing
items is therefore done on the file text before the board is loaded.
"""
import re

DEFAULT_TAGS = ("gr_line", "gr_arc", "gr_rect", "gr_circle", "gr_poly", "gr_text",
                "zone", "segment", "via", "arc")


def strip_board_file(path, tags=DEFAULT_TAGS, board_only=True):
    """drop top-level items with the given tags (and board-only footprints) from a .kicad_pcb"""
    txt = path.read_text()
    out, keep_from = [], 0
    i = txt.index("\n") + 1
    depth, start = 0, None
    while i < len(txt):
        c = txt[i]
        if c == '"':
            i += 1
            while txt[i] != '"':
                i += 2 if txt[i] == "\\" else 1
        elif c == "(":
            if depth == 0:
                start = i
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0 and start is not None:
                node = txt[start:i + 1]
                tag = re.match(r"\(([\w_]+)", node).group(1)
                drop = tag in tags or (board_only and tag == "footprint"
                                       and "board_only" in node.split("(pad")[0])
                if drop:
                    out.append(txt[keep_from:start].rstrip(" \t"))
                    keep_from = i + 1
                start = None
            if depth < 0:
                break
        i += 1
    out.append(txt[keep_from:])
    path.write_text("".join(out))
