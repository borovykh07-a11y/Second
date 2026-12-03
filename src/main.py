import configparser
import json
import os
import ssl
import struct
import sys
import zlib
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

DEFAULT_CONFIG_PATH = "config.ini"
SECTION_NAME = "settings"
MIN_ARGS_COUNT = 2
MIN_DEPTH = 1
MAX_DEPTH = 100
INITIAL_DEPTH = 0
EXIT_SUCCESS = 0
EXIT_ERROR = 1
REQUEST_TIMEOUT = 20
HTTP_NOT_FOUND = 404
PAIR_PARTS_COUNT = 2
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_BIT_DEPTH = 8
PNG_COLOR_RGB = 2
PNG_ZERO = 0
CRC_MASK = 0xFFFFFFFF
BYTE_MASK = 0xFF
BYTE_SHIFT = 8
CHAR_WIDTH = 5
CHAR_HEIGHT = 7
FONT_SCALE = 2
NODE_PAD_X = 14
NODE_PAD_Y = 10
NODE_GAP_X = 24
LAYER_GAP_Y = 70
CANVAS_MARGIN = 30
ARROW_SIZE = 6
USER_AGENT = "DependencyGraphVisualizer/1.0 (MIREA Student Project)"
CRATES_API_SUFFIX = "/api/v1/crates"
KROKI_MERMAID_PNG_URL = "https://kroki.io"

REQUIRED_KEYS = (
    "package_name",
    "repository_url",
    "test_repo_mode",
    "package_version",
    "output_image",
    "ascii_tree_mode",
    "max_depth",
)

ALLOWED_IMAGE_EXTS = (".png", ".svg", ".jpg", ".jpeg", ".pdf")
BOOL_TRUE_VALUES = ("true", "1", "yes", "on")
BOOL_FALSE_VALUES = ("false", "0", "no", "off")

COLOR_BG = (255, 255, 255)
COLOR_ROOT_FILL = (232, 242, 255)
COLOR_NODE_FILL = (245, 247, 250)
COLOR_BORDER = (52, 73, 94)
COLOR_TEXT = (20, 25, 30)
COLOR_EDGE = (90, 105, 120)
COLOR_CYCLE = (210, 50, 50)

FONT_5X7 = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11100", "10010", "10001", "10001", "10001", "10010", "11100"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "10010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("01110", "10000", "11110", "10001", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "10001", "01110"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    "_": ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def parse_bool(value, key_name):
    normalized = value.strip().lower()
    if normalized in BOOL_TRUE_VALUES:
        return True
    if normalized in BOOL_FALSE_VALUES:
        return False
    raise ValueError(
        f"Invalid boolean for '{key_name}': '{value}'"
    )


def validate_package_name(name):
    cleaned = name.strip()
    if not cleaned or " " in cleaned:
        raise ValueError(f"Invalid package_name: '{name}'")
    return cleaned


def validate_version(version):
    cleaned = version.strip()
    if not cleaned or " " in cleaned:
        raise ValueError(f"Invalid package_version: '{version}'")
    return cleaned


def validate_output_image(filename):
    cleaned = filename.strip()
    if not cleaned:
        raise ValueError("Parameter 'output_image' cannot be empty")
    _, ext = os.path.splitext(cleaned.lower())
    if ext not in ALLOWED_IMAGE_EXTS:
        raise ValueError(
            f"Unsupported image extension '{ext}' in '{filename}'"
        )
    return cleaned


def validate_max_depth(value):
    try:
        depth = int(value.strip())
    except ValueError as exc:
        raise ValueError(
            f"Parameter 'max_depth' must be integer, got '{value}'"
        ) from exc
    if depth < MIN_DEPTH or depth > MAX_DEPTH:
        raise ValueError(
            f"Parameter 'max_depth' must be in [{MIN_DEPTH}..{MAX_DEPTH}]"
        )
    return depth


def validate_repository(repo_path, is_test_mode):
    cleaned = repo_path.strip()
    if not cleaned:
        raise ValueError("Parameter 'repository_url' cannot be empty")
    if is_test_mode:
        if not os.path.isfile(cleaned):
            raise ValueError(
                f"Test repository file not found: '{cleaned}'"
            )
        return cleaned
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Invalid repository URL: '{cleaned}'")
    return cleaned.rstrip("/")


def load_raw_section(config_path):
    if not os.path.isfile(config_path):
        raise FileNotFoundError(f"Config file not found: '{config_path}'")
    parser = configparser.ConfigParser()
    try:
        parser.read(config_path, encoding="utf-8-sig")
    except configparser.Error as exc:
        raise ValueError(f"INI syntax error: {exc}") from exc
    if SECTION_NAME not in parser:
        raise ValueError(f"Missing required section [{SECTION_NAME}]")
    return parser[SECTION_NAME]


def parse_config(config_path):
    section = load_raw_section(config_path)
    for key in REQUIRED_KEYS:
        if key not in section:
            raise ValueError(f"Missing required parameter: '{key}'")
    test_mode = parse_bool(section["test_repo_mode"], "test_repo_mode")
    ascii_mode = parse_bool(section["ascii_tree_mode"], "ascii_tree_mode")
    return {
        "package_name": validate_package_name(section["package_name"]),
        "repository_url": validate_repository(
            section["repository_url"], test_mode
        ),
        "test_repo_mode": test_mode,
        "package_version": validate_version(section["package_version"]),
        "output_image": validate_output_image(section["output_image"]),
        "ascii_tree_mode": ascii_mode,
        "max_depth": validate_max_depth(section["max_depth"]),
    }


def is_uppercase_latin_package(name):
    return bool(name) and name.isalpha() and name.isupper() and name.isascii()


def parse_test_repo_line(line, line_num):
    if ":" not in line:
        raise ValueError(
            f"Test repo syntax error at line {line_num}: missing ':'"
        )
    parts = line.split(":", PAIR_PARTS_COUNT - 1)
    pkg = parts[0].strip()
    if not is_uppercase_latin_package(pkg):
        raise ValueError(
            f"Invalid test package name '{pkg}' at line {line_num}"
        )
    raw_deps = parts[1].replace(",", " ").split()
    deps = []
    for dep in raw_deps:
        if not is_uppercase_latin_package(dep):
            raise ValueError(
                f"Invalid dependency '{dep}' at line {line_num}"
            )
        if dep not in deps:
            deps.append(dep)
    return pkg, deps


def load_test_repository(file_path):
    repo_graph = {}
    with open(file_path, encoding="utf-8-sig") as handle:
        for line_num, raw_line in enumerate(handle, start=1):
            stripped = raw_line.strip()
            if not stripped:
                continue
            pkg, deps = parse_test_repo_line(stripped, line_num)
            repo_graph[pkg] = deps
    return repo_graph


def create_ssl_context():
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


def normalize_crates_base_url(repo_url):
    base = repo_url.rstrip("/")
    if not base.endswith(CRATES_API_SUFFIX):
        base = f"{base}{CRATES_API_SUFFIX}"
    return base


def fetch_bytes_from_url(url, body=None, content_type=None):
    headers = {"User-Agent": USER_AGENT}
    if content_type:
        headers["Content-Type"] = content_type
    request = Request(url, data=body, headers=headers)
    context = create_ssl_context()
    try:
        with urlopen(
            request, timeout=REQUEST_TIMEOUT, context=context
        ) as response:
            return response.read()
    except HTTPError as exc:
        if exc.code == HTTP_NOT_FOUND:
            raise RuntimeError(
                f"Package or version not found at '{url}'"
            ) from exc
        raise RuntimeError(
            f"HTTP error {exc.code} fetching '{url}'"
        ) from exc
    except URLError as exc:
        raise RuntimeError(
            f"Network error fetching '{url}': {exc.reason}"
        ) from exc

def fetch_json_from_url(url):
    raw_bytes = fetch_bytes_from_url(url)
    try:
        return json.loads(raw_bytes.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Invalid JSON response from '{url}'"
        ) from exc


def resolve_crate_version(base_url, crate_name, version_cache):
    if crate_name in version_cache:
        return version_cache[crate_name]
    encoded_pkg = quote(crate_name, safe="")
    url = f"{base_url}/{encoded_pkg}"
    payload = fetch_json_from_url(url)
    crate_info = payload.get("crate", {})
    version = (
        crate_info.get("default_version")
        or crate_info.get("max_stable_version")
        or crate_info.get("max_version")
    )
    if not version:
        raise RuntimeError(f"Cannot resolve version for '{crate_name}'")
    version_cache[crate_name] = version
    return version


def fetch_cargo_direct_deps(base_url, crate_name, version, deps_cache):
    cache_key = (crate_name, version)
    if cache_key in deps_cache:
        return deps_cache[cache_key]
    encoded_pkg = quote(crate_name, safe="")
    encoded_ver = quote(version, safe="")
    url = f"{base_url}/{encoded_pkg}/{encoded_ver}/dependencies"
    payload = fetch_json_from_url(url)
    raw_deps = payload.get("dependencies")
    if not isinstance(raw_deps, list):
        raise RuntimeError("Malformed response: missing 'dependencies'")
    names = []
    for item in raw_deps:
        crate_id = item.get("crate_id")
        kind = item.get("kind", "normal")
        if not crate_id or kind == "dev":
            continue
        if crate_id not in names:
            names.append(crate_id)
    deps_cache[cache_key] = names
    return names


def make_cargo_resolver(config):
    base_url = normalize_crates_base_url(config["repository_url"])
    root_name = config["package_name"]
    root_version = config["package_version"]
    version_cache = {root_name: root_version}
    deps_cache = {}

    def resolver(pkg_name):
        version = resolve_crate_version(
            base_url, pkg_name, version_cache
        )
        return fetch_cargo_direct_deps(
            base_url, pkg_name, version, deps_cache
        )

    return resolver


def make_test_resolver(config):
    repo_graph = load_test_repository(config["repository_url"])
    root_name = config["package_name"]
    if not is_uppercase_latin_package(root_name):
        raise ValueError(
            "In test mode 'package_name' must be uppercase Latin letters"
        )
    if root_name not in repo_graph:
        raise ValueError(
            f"Root package '{root_name}' not found in test repository"
        )

    def resolver(pkg_name):
        return repo_graph.get(pkg_name, [])

    return resolver


def build_graph_dfs(
    current_pkg,
    depth,
    max_depth,
    resolver,
    graph,
    active_path,
    cycles,
    visited_depth,
):
    if current_pkg not in graph:
        graph[current_pkg] = []
    if depth >= max_depth:
        return
    prev_depth = visited_depth.get(current_pkg)
    if prev_depth is not None and prev_depth <= depth:
        return
    visited_depth[current_pkg] = depth
    active_path.add(current_pkg)
    dependencies = resolver(current_pkg)
    graph[current_pkg] = list(dependencies)
    for dep in dependencies:
        if dep in active_path:
            cycle_edge = (current_pkg, dep)
            if cycle_edge not in cycles:
                cycles.append(cycle_edge)
            continue
        build_graph_dfs(
            dep,
            depth + 1,
            max_depth,
            resolver,
            graph,
            active_path,
            cycles,
            visited_depth,
        )
    active_path.remove(current_pkg)


def analyze_dependencies(config):
    resolver = (
        make_test_resolver(config)
        if config["test_repo_mode"]
        else make_cargo_resolver(config)
    )
    graph = {}
    cycles = []
    build_graph_dfs(
        config["package_name"],
        INITIAL_DEPTH,
        config["max_depth"],
        resolver,
        graph,
        set(),
        cycles,
        {},
    )
    return graph, cycles


def build_mermaid_diagram(root_pkg, graph, cycles):
    node_ids = {}
    for index, pkg in enumerate(graph.keys()):
        node_ids[pkg] = f"N{index}"
    cycle_set = set(cycles)
    lines = ["graph TD"]
    for pkg, node_id in node_ids.items():
        if pkg == root_pkg:
            lines.append(f'    {node_id}(["{pkg}"])')
        else:
            lines.append(f'    {node_id}["{pkg}"]')
    for src, deps in graph.items():
        src_id = node_ids[src]
        for dst in deps:
            if dst not in node_ids:
                continue
            dst_id = node_ids[dst]
            if (src, dst) in cycle_set:
                lines.append(f"    {src_id} -. cycle .-> {dst_id}")
            else:
                lines.append(f"    {src_id} --> {dst_id}")
    return "\n".join(lines)


def compute_node_levels(root_pkg, graph):
    levels = {root_pkg: 0}
    queue = [root_pkg]
    idx = 0
    while idx < len(queue):
        current = queue[idx]
        idx += 1
        next_level = levels[current] + 1
        for dep in graph.get(current, []):
            if dep not in levels:
                levels[dep] = next_level
                queue.append(dep)
    for pkg in graph:
        if pkg not in levels:
            levels[pkg] = 0
    return levels


def compute_layout(root_pkg, graph):
    levels = compute_node_levels(root_pkg, graph)
    layers = {}
    for pkg, lvl in levels.items():
        layers.setdefault(lvl, []).append(pkg)
    box_h = CHAR_HEIGHT * FONT_SCALE + NODE_PAD_Y * 2
    boxes = {}
    layer_widths = {}
    for lvl, pkgs in sorted(layers.items()):
        total_w = 0
        for pkg in pkgs:
            text_w = len(pkg) * (CHAR_WIDTH + 1) * FONT_SCALE
            w = text_w + NODE_PAD_X * 2
            boxes[pkg] = [0, 0, w, box_h]
            total_w += w
        total_w += NODE_GAP_X * max(0, len(pkgs) - 1)
        layer_widths[lvl] = total_w
    max_w = max(layer_widths.values()) if layer_widths else 100
    canvas_w = max_w + CANVAS_MARGIN * 2
    canvas_h = (
        len(layers) * box_h
        + max(0, len(layers) - 1) * LAYER_GAP_Y
        + CANVAS_MARGIN * 2
    )
    for lvl, pkgs in sorted(layers.items()):
        cur_x = (canvas_w - layer_widths[lvl]) // 2
        cur_y = CANVAS_MARGIN + lvl * (box_h + LAYER_GAP_Y)
        for pkg in pkgs:
            boxes[pkg][0] = cur_x
            boxes[pkg][1] = cur_y
            cur_x += boxes[pkg][2] + NODE_GAP_X
    return boxes, canvas_w, canvas_h


def set_pixel(buf, width, height, x, y, color):
    if 0 <= x < width and 0 <= y < height:
        offset = (y * width + x) * 3
        buf[offset] = color[0]
        buf[offset + 1] = color[1]
        buf[offset + 2] = color[2]


def draw_rect(buf, width, height, box, fill, border):
    x0, y0, w, h = box
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            is_edge = x in (x0, x0 + w - 1) or y in (y0, y0 + h - 1)
            set_pixel(buf, width, height, x, y, border if is_edge else fill)


def draw_line(buf, width, height, p0, p1, color):
    x0, y0 = p0
    x1, y1 = p1
    dx = abs(x1 - x0)
    dy = abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    while True:
        set_pixel(buf, width, height, x0, y0, color)
        if x0 == x1 and y0 == y1:
            break
        e2 = err * 2
        if e2 > -dy:
            err -= dy
            x0 += sx
        if e2 < dx:
            err += dx
            y0 += sy


def draw_label(buf, width, height, text, start_x, start_y, color):
    cursor_x = start_x
    for ch in text.upper():
        glyph = FONT_5X7.get(ch, FONT_5X7[" "])
        for row_idx, row in enumerate(glyph):
            for col_idx, bit in enumerate(row):
                if bit != "1":
                    continue
                for dy in range(FONT_SCALE):
                    for dx in range(FONT_SCALE):
                        px = cursor_x + col_idx * FONT_SCALE + dx
                        py = start_y + row_idx * FONT_SCALE + dy
                        set_pixel(buf, width, height, px, py, color)
        cursor_x += (CHAR_WIDTH + 1) * FONT_SCALE


def make_png_chunk(chunk_type, data):
    chunk = chunk_type + data
    crc = zlib.crc32(chunk) & CRC_MASK
    return struct.pack(">I", len(data)) + chunk + struct.pack(">I", crc)
def encode_rgb_png(buf, width, height):
    ihdr = struct.pack(
        ">IIBBBBB",
        width,
        height,
        PNG_BIT_DEPTH,
        PNG_COLOR_RGB,
        PNG_ZERO,
        PNG_ZERO,
        PNG_ZERO,
    )
    stride = width * 3
    rows = bytearray()
    for y in range(height):
        rows.append(PNG_ZERO)
        rows.extend(buf[y * stride : (y + 1) * stride])
    idat = zlib.compress(bytes(rows))
    return (
        PNG_SIGNATURE
        + make_png_chunk(b"IHDR", ihdr)
        + make_png_chunk(b"IDAT", idat)
        + make_png_chunk(b"IEND", b"")
    )


def render_local_graph_png(root_pkg, graph, cycles):
    boxes, width, height = compute_layout(root_pkg, graph)
    buf = bytearray(COLOR_BG * (width * height))
    cycle_set = set(cycles)
    for src, deps in graph.items():
        if src not in boxes:
            continue
        sx, sy, sw, sh = boxes[src]
        p0 = (sx + sw // 2, sy + sh)
        for dst in deps:
            if dst not in boxes:
                continue
            dx, dy, dw, _ = boxes[dst]
            p1 = (dx + dw // 2, dy)
            color = COLOR_CYCLE if (src, dst) in cycle_set else COLOR_EDGE
            draw_line(buf, width, height, p0, p1, color)
            draw_line(
                buf, width, height, p1, (p1[0] - 4, p1[1] - ARROW_SIZE), color
            )
            draw_line(
                buf, width, height, p1, (p1[0] + 4, p1[1] - ARROW_SIZE), color
            )
    for pkg, box in boxes.items():
        fill = COLOR_ROOT_FILL if pkg == root_pkg else COLOR_NODE_FILL
        draw_rect(buf, width, height, box, fill, COLOR_BORDER)
        draw_label(
            buf,
            width,
            height,
            pkg,
            box[0] + NODE_PAD_X,
            box[1] + NODE_PAD_Y,
            COLOR_TEXT,
        )
    return encode_rgb_png(buf, width, height)


def save_graph_png(mermaid_text, output_path, root_pkg, graph, cycles):
    try:
        image_bytes = fetch_bytes_from_url(
            KROKI_MERMAID_PNG_URL,
            body=mermaid_text.encode("utf-8"),
            content_type="text/plain; charset=utf-8",
        )
        if not image_bytes.startswith(PNG_SIGNATURE):
            raise RuntimeError("Invalid PNG returned by renderer")
    except RuntimeError:
        image_bytes = render_local_graph_png(root_pkg, graph, cycles)
    with open(output_path, "wb") as handle:
        handle.write(image_bytes)


def render_ascii_subtree(
    node,
    graph,
    prefix,
    is_last,
    depth,
    max_depth,
    active_path,
    lines,
):
    connector = "└── " if is_last else "├── "
    if node in active_path:
        lines.append(f"{prefix}{connector}{node} [cycle]")
        return
    lines.append(f"{prefix}{connector}{node}")
    if depth >= max_depth:
        return
    deps = graph.get(node, [])
    if not deps:
        return
    child_prefix = prefix + ("    " if is_last else "│   ")
    active_path.add(node)
    for idx, dep in enumerate(deps):
        last_child = idx == len(deps) - 1
        render_ascii_subtree(
            dep,
            graph,
            child_prefix,
            last_child,
            depth + 1,
            max_depth,
            active_path,
            lines,
        )
    active_path.remove(node)


def print_ascii_tree(root_pkg, graph, max_depth):
    print(f"ASCII dependency tree for '{root_pkg}' (max_depth={max_depth}):")
    lines = [root_pkg]
    deps = graph.get(root_pkg, [])
    active_path = {root_pkg}
    for idx, dep in enumerate(deps):
        last_child = idx == len(deps) - 1
        render_ascii_subtree(
            dep,
            graph,
            "",
            last_child,
            INITIAL_DEPTH + 1,
            max_depth,
            active_path,
            lines,
        )
    for line in lines:
        print(line)


def main():
    config_path = (
        sys.argv[MIN_ARGS_COUNT - 1]
        if len(sys.argv) >= MIN_ARGS_COUNT
        else DEFAULT_CONFIG_PATH
    )
    try:
        config = parse_config(config_path)
        graph, cycles = analyze_dependencies(config)
        mermaid_text = build_mermaid_diagram(
            config["package_name"], graph, cycles
        )
        save_graph_png(
            mermaid_text,
            config["output_image"],
            config["package_name"],
            graph,
            cycles,
        )
    except (FileNotFoundError, ValueError, RuntimeError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(EXIT_ERROR)
    print("Mermaid diagram:")
    print(mermaid_text)
    print(f"\nSaved PNG graph to: {config['output_image']}")
    if config["ascii_tree_mode"]:
        print()
        print_ascii_tree(
            config["package_name"], graph, config["max_depth"]
        )
    sys.exit(EXIT_SUCCESS)


if __name__ == "__main__":
    main()