"""Public package exports for html-shrinker."""

from .core import HTMLShrinker
from .core import InvalidHTMLInputError
from .defaults import arguments, attributes, tags

__all__ = [
    "HTMLShrinker",
    "InvalidHTMLInputError",
    "tags",
    "arguments",
    "attributes",
]
