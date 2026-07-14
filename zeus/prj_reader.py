import gzip


def _parse_perl_string(s, pos):
    if s[pos] == "'":
        return _parse_perl_sq_string(s, pos)
    if s[pos] == '"':
        return _parse_perl_dq_string(s, pos)
    return None, pos


def _parse_perl_sq_string(s, pos):
    """Parse a single-quoted Perl string."""
    end = pos + 1
    while end < len(s):
        if s[end] == "'":
            return s[pos + 1:end], end + 1
        if s[end] == "\\":
            end += 1
        end += 1
    return None, pos


def _parse_perl_dq_string(s, pos):
    """Parse a double-quoted Perl string with escape sequences."""
    end = pos + 1
    result = []
    while end < len(s):
        ch = s[end]
        if ch == '"':
            return "".join(result), end + 1
        if ch == "\\":
            end += 1
            if end >= len(s):
                break
            esc = s[end]
            if esc == 'n':
                result.append('\n')
            elif esc == 't':
                result.append('\t')
            elif esc == 'r':
                result.append('\r')
            elif esc == '\\':
                result.append('\\')
            elif esc == '"':
                result.append('"')
            elif esc == "'":
                result.append("'")
            elif esc == 'x':
                # \xXX or \x{XXXX}
                end += 1
                if end < len(s) and s[end] == '{':
                    end += 1
                    hex_digits = []
                    while end < len(s) and s[end] != '}':
                        hex_digits.append(s[end])
                        end += 1
                    if end < len(s):
                        end += 1  # skip '}'
                    if hex_digits:
                        cp = int("".join(hex_digits), 16)
                        result.append(chr(cp))
                else:
                    hex_digits = []
                    while end < len(s) and s[end] in '0123456789abcdefABCDEF':
                        hex_digits.append(s[end])
                        end += 1
                    if hex_digits:
                        cp = int("".join(hex_digits), 16)
                        result.append(chr(cp))
                    else:
                        result.append('x')
                    end -= 1
            else:
                result.append(esc)
        else:
            result.append(ch)
        end += 1
    return None, pos


def _parse_perl_number(s, pos):
    end = pos
    if end < len(s) and s[end] in "+-":
        end += 1
    while end < len(s) and (s[end].isdigit() or s[end] == '.'):
        end += 1
    if end < len(s) and s[end] in "eE":
        end += 1
        if end < len(s) and s[end] in "+-":
            end += 1
        while end < len(s) and s[end].isdigit():
            end += 1
    if end > pos:
        return float(s[pos:end]), end
    return None, pos


def _skip_ws(s, pos):
    while pos < len(s) and s[pos] in " \t\r\n":
        pos += 1
    return pos


def _parse_perl_value(s, pos):
    pos = _skip_ws(s, pos)
    if pos >= len(s):
        return None, pos
    ch = s[pos]
    if ch == "'" or ch == '"':
        return _parse_perl_string(s, pos)
    if ch == "(":
        return _parse_perl_array_inner(s, pos)
    if ch == "[":
        return _parse_perl_array_ref(s, pos)
    if ch in "+-.0123456789":
        return _parse_perl_number(s, pos)
    return None, pos


def _parse_perl_array_inner(s, pos):
    items = []
    pos += 1
    while pos < len(s):
        pos = _skip_ws(s, pos)
        if pos >= len(s):
            break
        if s[pos] == ")":
            pos += 1
            return items, pos
        if s[pos] == ",":
            pos += 1
            continue
        val, pos = _parse_perl_value(s, pos)
        if val is not None or pos > _skip_ws(s, min(pos + 1, len(s))):
            items.append(val)
    return items, min(pos, len(s))


def _parse_perl_array_ref(s, pos):
    items = []
    pos += 1
    while pos < len(s):
        pos = _skip_ws(s, pos)
        if pos >= len(s):
            break
        if s[pos] == "]":
            pos += 1
            return items, pos
        if s[pos] == ",":
            pos += 1
            continue
        val, pos = _parse_perl_value(s, pos)
        items.append(val)
    return items, min(pos, len(s))


def _parse_perl_array_line(line):
    """Parse a line like @x = (1.0, 2.0, 3.0);"""
    eq = line.find("=")
    if eq < 0:
        return None
    pos = line.index("(") if "(" in line else eq + 1
    items, _ = _parse_perl_array_inner(line, pos)
    return items


def _parse_perl_scalar_line(line):
    """Parse a line like $old_group = 'name';"""
    parts = line.split("=", 1)
    if len(parts) < 2:
        return None
    val_str = parts[1].strip().rstrip(";").strip()
    if val_str.startswith("'") and val_str.endswith("'"):
        return val_str[1:-1]
    return val_str


def _extract_args_dict(args_str):
    """Parse @args = (k1, v1, k2, v2, ...) into a dict."""
    items = _parse_perl_array_line(args_str)
    if items is None:
        return {}
    result = {}
    for i in range(0, len(items) - 1, 2):
        key = str(items[i]) if items[i] is not None else ""
        val = items[i + 1] if i + 1 < len(items) else None
        result[key] = val
    return result


def read_athena_prj(filepath):
    """Read a gzipped Athena project file and return a list of data records.

    Each record is a dict with keys:
        name      -- dataset name (from the 'label' arg or $old_group)
        group     -- internal group name ($old_group)
        energy    -- numpy array of energy/k values (@x)
        xmu       -- numpy array of xmu/chi values (@y)
        is_xmu    -- True if the data is mu(E), False if chi(k)
        is_chi    -- True if the data is chi(k)
        bkg_z     -- element symbol
        bkg_e0    -- E0 value (eV)
        args      -- raw dict of all @args parameters
    """
    import numpy as np

    records = []
    with gzip.open(filepath, "rt", encoding="ascii", errors="replace") as fh:
        lines = fh.readlines()

    i = 0
    while i < len(lines):
        line = lines[i].rstrip("\n").rstrip("\r")
        if "$old_group" in line:
            group_name = _parse_perl_scalar_line(line)
            curr = {"group": group_name, "args_raw": [], "x_raw": [], "y_raw": []}
            i += 1
            while i < len(lines):
                cline = lines[i].rstrip("\n").rstrip("\r")
                if "[record]" in cline:
                    i += 1
                    break
                if cline.startswith("@args"):
                    curr["args_raw"].append(cline)
                elif cline.startswith("@x"):
                    curr["x_raw"].append(cline)
                elif cline.startswith("@y"):
                    curr["y_raw"].append(cline)
                elif "= (" in cline and cline.strip().startswith(("$", "@", "%")):
                    pass
                i += 1

            x_items = _parse_perl_array_line("".join(curr["x_raw"]))
            y_items = _parse_perl_array_line("".join(curr["y_raw"]))
            args_dict = _extract_args_dict("".join(curr["args_raw"]))

            name = args_dict.get("label", group_name)
            if name is None:
                name = group_name

            x_arr = np.array([float(v) for v in x_items if v is not None], dtype=np.float64)
            y_arr = np.array([float(v) for v in y_items if v is not None], dtype=np.float64)

            records.append({
                "name": str(name) if name else "",
                "group": str(group_name) if group_name else "",
                "energy": x_arr,
                "xmu": y_arr,
                "is_xmu": args_dict.get("is_xmu", 1),
                "is_chi": args_dict.get("is_chi", 0),
                "bkg_z": args_dict.get("bkg_z", ""),
                "bkg_e0": args_dict.get("bkg_e0", 0),
                "args": args_dict,
            })
        else:
            i += 1

    return records
