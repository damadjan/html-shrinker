"""Default presets for :class:`html_shrinker.HTMLShrinker`."""

# Default noisy tags to remove in common extraction workflows.
tags: list[str] = [
    "head",
    "header",
    "script",
    "noscript",
    "style",
    "input",
    "button",
    "select",
    "option",
    "textarea",
    "footer",
    "svg",
    "path",
]

# Attribute defaults for constructor `attributes=...`.
arguments: list[str] = [
    "id",
    "class",
    "style",
    "title",
    "hidden",
]

# Alias with conventional naming for users who prefer it.
attributes = arguments

__all__ = ["tags", "arguments", "attributes"]
