import configparser
import json
import os
import ssl
import sys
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
REQUEST_TIMEOUT = 15
HTTP_NOT_FOUND = 404
PAIR_PARTS_COUNT = 2
USER_AGENT = "DependencyGraphVisualizer/1.0 (MIREA Student Project)"
CRATES_API_SUFFIX = "/api/v1/crates"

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


def fetch_json_from_url(url):
    request = Request(url, headers={"User-Agent": USER_AGENT})
    context = create_ssl_context()
    try:
        with urlopen(
            request, timeout=REQUEST_TIMEOUT, context=context
        ) as response:
            raw_data = response.read().decode("utf-8")
            return json.loads(raw_data)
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


def postorder_dfs(node, graph, visited, active_path, order):
    if node in visited:
        return
    active_path.add(node)
    for dep in graph.get(node, []):
        if dep in active_path:
            continue
        postorder_dfs(dep, graph, visited, active_path, order)
    active_path.remove(node)
    visited.add(node)
    order.append(node)


def compute_load_order(root_pkg, graph):
    visited = set()
    order = []
    postorder_dfs(root_pkg, graph, visited, set(), order)
    return order


def print_load_order(root_pkg, max_depth, load_order, cycles):
    print(f"Dependency load order for '{root_pkg}' (max_depth={max_depth}):")
    for idx, pkg in enumerate(load_order, start=1):
        role = " (root)" if pkg == root_pkg else ""
        print(f"  {idx}. {pkg}{role}")
    if cycles:
        print("Note: cyclic edges broken during topological ordering:")
        for src, dst in cycles:
            print(f"  {src} -> {dst}")


def main():
    config_path = (
        sys.argv[MIN_ARGS_COUNT - 1]
        if len(sys.argv) >= MIN_ARGS_COUNT
        else DEFAULT_CONFIG_PATH
    )
    try:
        config = parse_config(config_path)
        graph, cycles = analyze_dependencies(config)
        load_order = compute_load_order(config["package_name"], graph)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(EXIT_ERROR)
    print_load_order(
        config["package_name"],
        config["max_depth"],
        load_order,
        cycles,
    )
    sys.exit(EXIT_SUCCESS)


if __name__ == "__main__":
    main()