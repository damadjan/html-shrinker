from __future__ import annotations

"""Core HTML shrinking implementation."""

import re
from typing import Literal

from lxml import etree, html


class InvalidHTMLInputError(ValueError):
    """Raised when input is not a valid HTML document for shrinking."""


class HTMLShrinker:
    """Shrink noisy HTML for LLM-oriented extraction workflows.

    The shrinker can:
    - remove selected tags or keep only selected tags
    - remove selected attributes or keep only selected attributes
    - strip text content while preserving tags
    - remove HTML comments
    - flatten nested single-child div wrappers
    - collapse inter-tag whitespace
    """

    def __init__(
        self,
        *,
        tag_mode: Literal["remove", "keep"] = "remove",
        tags: list[str] | None = None,
        attribute_mode: Literal["remove", "keep"] = "remove",
        attributes: list[str] | None = None,
        strip_innertext: bool = False,
        remove_comments: bool = True,
        flatten_single_child_divs: bool = True,
        collapse_between_tags: bool = True,
    ) -> None:
        """Create a configured HTML shrinker.

        Args:
            tag_mode: Tag filtering strategy. Use ``"remove"`` to remove tags in
                ``tags``, or ``"keep"`` to keep only tags in ``tags`` (plus
                ``html`` and ``body``).
            tags: Tag names used by ``tag_mode``. Compared case-insensitively.
            attribute_mode: Attribute filtering strategy. Use ``"remove"`` to
                remove attributes in ``attributes``, or ``"keep"`` to keep only
                attributes in ``attributes``.
            attributes: Attribute names used by ``attribute_mode``. Compared
                case-insensitively.
            strip_innertext: If ``True``, remove text nodes from the HTML while
                preserving the element structure.
            remove_comments: If ``True``, remove HTML comments.
            flatten_single_child_divs: If ``True``, flatten ``div > div`` chains
                where each parent ``div`` has a single child ``div``.
            collapse_between_tags: If ``True``, collapse whitespace between tags
                (``">   <"`` becomes ``"><"``).

        Raises:
            ValueError: If ``tag_mode``/``attribute_mode`` is invalid, or if
                ``keep`` mode is used with an empty allowlist.
        """
        self.tag_mode = tag_mode
        self.tags = list(tags) if tags else []
        self.attribute_mode = attribute_mode
        self.attributes = list(attributes) if attributes else []
        self.strip_innertext = strip_innertext
        self.remove_comments = remove_comments
        self.flatten_single_child_divs = flatten_single_child_divs
        self.collapse_between_tags = collapse_between_tags
        self._validate_config()

    def _validate_config(self) -> None:
        if self.tag_mode not in ("remove", "keep"):
            raise ValueError("tag_mode must be 'remove' or 'keep'")
        if self.attribute_mode not in ("remove", "keep"):
            raise ValueError("attribute_mode must be 'remove' or 'keep'")
        if self.tag_mode == "keep" and not self.tags:
            raise ValueError("tags must be non-empty when tag_mode='keep'")
        if self.attribute_mode == "keep" and not self.attributes:
            raise ValueError("attributes must be non-empty when attribute_mode='keep'")

    def shrink(self, source: str) -> str:
        """Shrink a valid HTML document string.

        Args:
            source: Raw HTML document string.

        Returns:
            The cleaned/shrunk HTML string.

        Raises:
            TypeError: If ``source`` is not a string.
            InvalidHTMLInputError: If ``source`` is not a valid full HTML
                document string or parsing fails.
        """
        raw_html = self._validate_html_source(source)

        parser = html.HTMLParser(remove_comments=False)
        try:
            tree = html.fromstring(raw_html, parser=parser)
        except (etree.ParserError, etree.XMLSyntaxError, ValueError) as exc:
            raise InvalidHTMLInputError("failed to parse HTML input") from exc

        self._remove_nodes(tree)
        self._remove_attributes(tree)
        if self.flatten_single_child_divs:
            self._flatten_single_child_divs(tree)
        if self.strip_innertext:
            self._strip_innertext(tree)

        cleaned = html.tostring(tree, encoding="unicode", method="html")
        if self.collapse_between_tags:
            cleaned = re.sub(r">\s+<", "><", cleaned)
        return cleaned.strip()

    def _validate_html_source(self, source: str) -> str:
        if not isinstance(source, str):
            raise TypeError("source must be a string containing HTML")

        raw_html = source.strip()
        if not raw_html:
            raise InvalidHTMLInputError("source must be a non-empty HTML document string")

        has_html_open = re.search(r"<html\b", raw_html, flags=re.IGNORECASE) is not None
        has_html_close = re.search(r"</html\s*>", raw_html, flags=re.IGNORECASE) is not None
        if not has_html_open or not has_html_close:
            raise InvalidHTMLInputError("source must be a full HTML document with <html>...</html>")

        return raw_html

    def _remove_nodes(self, tree: etree._Element) -> None:
        if self.tag_mode == "remove":
            tag_set = {t.lower() for t in self.tags}
            for element in list(tree.iter()):
                if self._is_html_element(element) and self._local_tag(element).lower() in tag_set:
                    parent = element.getparent()
                    if parent is not None:
                        parent.remove(element)
        else:
            keep_set = {t.lower() for t in self.tags}
            keep_set.update({"html", "body"})
            for element in list(tree.iter()):
                if self._is_html_element(element) and self._local_tag(element).lower() not in keep_set:
                    parent = element.getparent()
                    if parent is not None:
                        parent.remove(element)

        if self.remove_comments:
            for element in tree.xpath("//comment()"):
                parent = getattr(element, "getparent", lambda: None)()
                if parent is not None:
                    parent.remove(element)

    def _remove_attributes(self, tree: etree._Element) -> None:
        if self.attribute_mode == "remove":
            remove_set = {a.lower() for a in self.attributes}
            if not remove_set:
                return
            for element in tree.iter():
                if not self._is_html_element(element):
                    continue
                for attr in list(element.attrib):
                    if attr.lower() in remove_set:
                        del element.attrib[attr]
        else:
            keep_set = {a.lower() for a in self.attributes}
            for element in tree.iter():
                if not self._is_html_element(element):
                    continue
                for attr in list(element.attrib):
                    if attr.lower() not in keep_set:
                        del element.attrib[attr]

    def _flatten_single_child_divs(self, tree: etree._Element) -> None:
        while True:
            changed = False
            divs = list(tree.xpath("//div[count(*) = 1 and child::div]"))
            for div in divs:
                children = div.getchildren()
                if len(children) == 1 and children[0].tag == "div":
                    child_div = children[0]
                    if child_div.text:
                        div.text = (div.text or "") + child_div.text
                    for grandchild in list(child_div):
                        div.append(grandchild)
                    if child_div.tail:
                        div.tail = (div.tail or "") + child_div.tail
                    div.remove(child_div)
                    changed = True
            if not changed:
                return

    def _strip_innertext(self, tree: etree._Element) -> None:
        for element in tree.iter():
            if not self._is_html_element(element):
                continue
            element.text = None
            element.tail = None

    @staticmethod
    def _is_html_element(element: etree._Element) -> bool:
        return isinstance(getattr(element, "tag", None), str)

    @staticmethod
    def _local_tag(element: etree._Element) -> str:
        tag = element.tag
        if "}" in tag:
            return tag.split("}", 1)[1]
        return tag
