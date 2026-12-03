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
EXIT_SUCCESS = 0
EXIT_ERROR = 1
REQUEST_TIMEOUT = 15
HTTP_NOT_FOUND = 404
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


def create_ssl_context():
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


def build_cargo_deps_url(repo_url, package_name, version):
    base = repo_url.rstrip("/")
    if not base.endswith(CRATES_API_SUFFIX):
        base = f"{base}{CRATES_API_SUFFIX}"
    encoded_pkg = quote(package_name, safe="")
    encoded_ver = quote(version, safe="")
    return f"{base}/{encoded_pkg}/{encoded_ver}/dependencies"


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


def extract_cargo_dependencies(payload):
    raw_deps = payload.get("dependencies")
    if not isinstance(raw_deps, list):
        raise RuntimeError("Malformed response: missing 'dependencies'")
    dependencies = []
    for item in raw_deps:
        crate_id = item.get("crate_id")
        if not crate_id:
            continue
        dependencies.append(
            {
                "name": crate_id,
                "req": item.get("req", "*"),
                "kind": item.get("kind", "normal"),
                "optional": bool(item.get("optional", False)),
            }
        )
    return dependencies


def get_direct_dependencies(config):
    if config["test_repo_mode"]:
        raise RuntimeError(
            "Test repository mode will be supported in Stage 3"
        )
    url = build_cargo_deps_url(
        config["repository_url"],
        config["package_name"],
        config["package_version"],
    )
    payload = fetch_json_from_url(url)
    return extract_cargo_dependencies(payload)


def print_dependencies(package_name, version, dependencies):
    print(f"Direct dependencies for {package_name} ({version}):")
    if not dependencies:
        print("  (none)")
        return
    for dep in dependencies:
        opt_tag = " [optional]" if dep["optional"] else ""
        print(
            f"  - {dep['name']} ({dep['req']}) "
            f"[{dep['kind']}]{opt_tag}"
        )


def main():
    config_path = (
        sys.argv[MIN_ARGS_COUNT - 1]
        if len(sys.argv) >= MIN_ARGS_COUNT
        else DEFAULT_CONFIG_PATH
    )
    try:
        config = parse_config(config_path)
        dependencies = get_direct_dependencies(config)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(EXIT_ERROR)
    print_dependencies(
        config["package_name"],
        config["package_version"],
        dependencies,
    )
    sys.exit(EXIT_SUCCESS)


if __name__ == "__main__":
    main()