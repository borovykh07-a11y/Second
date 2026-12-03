import configparser
import os
import sys
from urllib.parse import urlparse

DEFAULT_CONFIG_PATH = "config.ini"
SECTION_NAME = "settings"
MIN_ARGS_COUNT = 2
MIN_DEPTH = 1
MAX_DEPTH = 100
EXIT_SUCCESS = 0
EXIT_ERROR = 1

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
    return cleaned


def load_raw_section(config_path):
    if not os.path.isfile(config_path):
        raise FileNotFoundError(f"Config file not found: '{config_path}'")
    parser = configparser.ConfigParser()
    try:
        parser.read(config_path, encoding="utf-8")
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


def print_config(config):
    for key, value in config.items():
        print(f"{key} = {value}")


def main():
    config_path = (
        sys.argv[MIN_ARGS_COUNT - 1]
        if len(sys.argv) >= MIN_ARGS_COUNT
        else DEFAULT_CONFIG_PATH
    )
    try:
        config = parse_config(config_path)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        sys.exit(EXIT_ERROR)
    print_config(config)
    sys.exit(EXIT_SUCCESS)


if __name__ == "__main__":
    main()