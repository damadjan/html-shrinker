from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import pytest
from lxml import html

from html_shrinker import HTMLShrinker
from html_shrinker.defaults import tags as default_tags


FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "enterprise_stress_homepage.html"


def _parse(markup: str) -> html.HtmlElement:
    parser = html.HTMLParser(remove_comments=False)
    return html.fromstring(markup, parser=parser)


def _summarize(markup: str) -> tuple[Counter[str], Counter[str], int]:
    tree = _parse(markup)
    tag_counts: Counter[str] = Counter()
    attr_counts: Counter[str] = Counter()
    for element in tree.iter():
        if isinstance(getattr(element, "tag", None), str):
            tag = element.tag.split("}", 1)[-1].lower()
            tag_counts[tag] += 1
            for attr in element.attrib:
                attr_counts[attr.lower()] += 1
    return tag_counts, attr_counts, len(tree.xpath("//comment()"))


@pytest.fixture(scope="module")
def enterprise_html() -> str:
    return FIXTURE_PATH.read_text(encoding="utf-8")


def test_fixture_baseline_contract_is_stable(enterprise_html: str) -> None:
    tags, attrs, comment_count = _summarize(enterprise_html)
    assert tags["a"] == 11
    assert attrs["href"] == 11
    assert tags["p"] == 29
    assert tags["script"] == 2
    assert tags["style"] == 1
    assert tags["img"] == 0
    assert tags["i"] == 0
    assert comment_count == 15


def test_keep_only_href_attribute_leaves_only_href_attrs(enterprise_html: str) -> None:
    result = HTMLShrinker(
        attribute_mode="keep",
        attributes=["href"],
        remove_comments=False,
        flatten_single_child_divs=False,
        collapse_between_tags=False,
    ).shrink(enterprise_html)
    tags, attrs, _ = _summarize(result)
    assert set(attrs) == {"href"}
    assert attrs["href"] == 11
    assert tags["a"] == 11


def test_remove_selected_attributes_only(enterprise_html: str) -> None:
    result = HTMLShrinker(
        attribute_mode="remove",
        attributes=["class", "id", "style"],
        remove_comments=False,
        flatten_single_child_divs=False,
        collapse_between_tags=False,
    ).shrink(enterprise_html)
    _, attrs, _ = _summarize(result)
    assert "class" not in attrs
    assert "id" not in attrs
    assert "style" not in attrs
    assert attrs["href"] == 11
    assert attrs["data-target"] == 19


def test_keep_selected_attributes_only(enterprise_html: str) -> None:
    result = HTMLShrinker(
        attribute_mode="keep",
        attributes=["id", "class"],
        remove_comments=False,
        flatten_single_child_divs=False,
        collapse_between_tags=False,
    ).shrink(enterprise_html)
    _, attrs, _ = _summarize(result)
    assert set(attrs) == {"class", "id"}
    assert attrs["class"] == 286
    assert attrs["id"] == 34


def test_remove_img_p_i_tags_removes_paragraphs_and_target_tags(enterprise_html: str) -> None:
    baseline_tags, _, _ = _summarize(enterprise_html)
    result = HTMLShrinker(
        tags=["img", "p", "i"],
        remove_comments=False,
        flatten_single_child_divs=False,
        collapse_between_tags=False,
    ).shrink(enterprise_html)
    tags, _, _ = _summarize(result)
    assert baseline_tags["p"] > 0
    assert tags["p"] == 0
    assert tags["img"] == 0
    assert tags["i"] == 0


def test_remove_script_style_head_tags_removes_all_three(enterprise_html: str) -> None:
    result = HTMLShrinker(
        tags=["script", "style", "head"],
        remove_comments=False,
        flatten_single_child_divs=False,
        collapse_between_tags=False,
    ).shrink(enterprise_html)
    tags, _, _ = _summarize(result)
    assert tags["script"] == 0
    assert tags["style"] == 0
    assert tags["head"] == 0


def test_keep_mode_only_keeps_declared_tags_plus_html_body(enterprise_html: str) -> None:
    result = HTMLShrinker(
        tag_mode="keep",
        tags=["main", "section", "h2", "h3", "p", "a", "ul", "li"],
        remove_comments=True,
        flatten_single_child_divs=False,
        collapse_between_tags=False,
    ).shrink(enterprise_html)
    tags, _, comment_count = _summarize(result)
    assert set(tags).issubset({"html", "body", "main", "section", "h2", "h3", "p", "a", "ul", "li"})
    assert tags["main"] == 1
    assert tags["section"] == 9
    assert tags["p"] == 9
    assert tags["div"] == 0
    assert tags["script"] == 0
    assert comment_count == 0


def test_default_remove_comments_true_drops_fixture_comments(enterprise_html: str) -> None:
    result = HTMLShrinker().shrink(enterprise_html)
    _, _, comment_count = _summarize(result)
    assert comment_count == 0


def test_remove_comments_false_keeps_fixture_comments(enterprise_html: str) -> None:
    result = HTMLShrinker(
        remove_comments=False,
        flatten_single_child_divs=False,
        collapse_between_tags=False,
    ).shrink(enterprise_html)
    _, _, comment_count = _summarize(result)
    assert comment_count == 15


def test_flatten_single_child_divs_reduces_expected_div_count(enterprise_html: str) -> None:
    unflattened = HTMLShrinker(
        remove_comments=False,
        flatten_single_child_divs=False,
        collapse_between_tags=False,
    ).shrink(enterprise_html)
    flattened = HTMLShrinker(
        remove_comments=False,
        flatten_single_child_divs=True,
        collapse_between_tags=False,
    ).shrink(enterprise_html)
    unflat_tags, _, _ = _summarize(unflattened)
    flat_tags, _, _ = _summarize(flattened)
    assert unflat_tags["div"] == 169
    assert flat_tags["div"] == 164
    assert flat_tags["div"] < unflat_tags["div"]


def test_collapse_between_tags_removes_intertag_whitespace(enterprise_html: str) -> None:
    no_collapse = HTMLShrinker(
        remove_comments=False,
        flatten_single_child_divs=False,
        collapse_between_tags=False,
    ).shrink(enterprise_html)
    collapsed = HTMLShrinker(
        remove_comments=False,
        flatten_single_child_divs=False,
        collapse_between_tags=True,
    ).shrink(enterprise_html)
    assert re.search(r">\s+<", no_collapse) is not None
    assert re.search(r">\s+<", collapsed) is None
    assert len(collapsed) < len(no_collapse)


def test_default_tags_remove_all_configured_noisy_tags(enterprise_html: str) -> None:
    result = HTMLShrinker(
        tags=list(default_tags),
        remove_comments=True,
    ).shrink(enterprise_html)
    tag_counts, _, _ = _summarize(result)
    for tag in default_tags:
        assert tag_counts[tag] == 0
    assert tag_counts["section"] == 9
    assert tag_counts["p"] > 0


def test_non_string_input_raises_type_error() -> None:
    with pytest.raises(TypeError):
        HTMLShrinker().shrink(123)  # type: ignore[arg-type]


def test_keep_tag_mode_requires_non_empty_tags() -> None:
    with pytest.raises(ValueError):
        HTMLShrinker(tag_mode="keep", tags=[])


def test_keep_attribute_mode_requires_non_empty_attributes() -> None:
    with pytest.raises(ValueError):
        HTMLShrinker(attribute_mode="keep", attributes=[])
