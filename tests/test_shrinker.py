import pytest

from html_shrinker import HTMLShrinker, InvalidHTMLInputError
from html_shrinker.defaults import arguments, tags


def test_default_does_not_remove_tags_and_collapses_whitespace() -> None:
    raw = """
    <html>
      <head><title>Drop me</title><script>bad()</script></head>
      <body>
        <div>alpha</div>
        <script>still bad()</script>
      </body>
    </html>
    """
    result = HTMLShrinker().shrink(raw)
    assert "<head>" in result
    assert "<script>" in result
    assert "><" in result
    assert "alpha" in result


def test_can_keep_script_if_configured() -> None:
    raw = "<html><body><script>keep()</script><p>x</p></body></html>"
    result = HTMLShrinker(tags=["style"], remove_comments=False).shrink(raw)
    assert "<script>keep()</script>" in result
    assert "<p>x</p>" in result


def test_flattens_nested_single_child_divs() -> None:
    raw = "<html><body><div><div><div><p>hello</p></div></div></div></body></html>"
    result = HTMLShrinker().shrink(raw)
    assert "<p>hello</p>" in result
    assert "<div><div><div>" not in result


def test_default_does_not_remove_any_attributes() -> None:
    raw = '<html><body><p class="x" id="y">hello</p></body></html>'
    result = HTMLShrinker().shrink(raw)
    assert 'class="x"' in result
    assert 'id="y"' in result


def test_remove_attributes_mode() -> None:
    raw = '<html><body><p class="x" id="y" data-k="z">hello</p></body></html>'
    result = HTMLShrinker(attributes=["class", "id"]).shrink(raw)
    assert 'class="x"' not in result
    assert 'id="y"' not in result
    assert 'data-k="z"' in result


def test_keep_tags_mode() -> None:
    raw = "<html><body><main><p>ok</p><script>bad()</script></main></body></html>"
    result = HTMLShrinker(
        tag_mode="keep",
        tags=["main", "p"],
        remove_comments=False,
    ).shrink(raw)
    assert "<p>ok</p>" in result
    assert "<script>" not in result
    assert "<main>" in result


def test_keep_attributes_mode() -> None:
    raw = '<html><body><p class="x" id="y" data-k="z">hello</p></body></html>'
    result = HTMLShrinker(
        attribute_mode="keep",
        attributes=["id"],
    ).shrink(raw)
    assert 'id="y"' in result
    assert 'class="x"' not in result
    assert 'data-k="z"' not in result


def test_strip_innertext_removes_text_content_but_keeps_tags() -> None:
    raw = "<html><body><p>a90sdfh0a89shndasibndouiasndioasnasiondas</p></body></html>"
    result = HTMLShrinker(strip_innertext=True).shrink(raw)
    assert "<p></p>" in result
    assert "a90sdfh0a89shndasibndouiasndioasnasiondas" not in result


def test_strip_innertext_removes_nested_text_and_tails() -> None:
    raw = "<html><body><p>Hello <a href='/x'>world</a> again</p></body></html>"
    result = HTMLShrinker(strip_innertext=True).shrink(raw)
    assert "<p><a href=\"/x\"></a></p>" in result
    assert "Hello" not in result
    assert "world" not in result
    assert "again" not in result


def test_default_tags_preset_removes_default_noisy_tags() -> None:
    raw = "<html><head><script>bad()</script></head><body><p>ok</p></body></html>"
    result = HTMLShrinker(tags=list(tags)).shrink(raw)
    assert "<head>" not in result
    assert "<script>" not in result
    assert "<p>ok</p>" in result


def test_defaults_module_exposes_tags_and_arguments() -> None:
    assert isinstance(tags, list)
    assert isinstance(arguments, list)


def test_non_string_input_raises_type_error() -> None:
    with pytest.raises(TypeError):
        HTMLShrinker().shrink(123)  # type: ignore[arg-type]


def test_non_html_string_raises_custom_exception() -> None:
    with pytest.raises(InvalidHTMLInputError):
        HTMLShrinker().shrink("just plain text")


def test_html_fragment_string_raises_custom_exception() -> None:
    with pytest.raises(InvalidHTMLInputError):
        HTMLShrinker().shrink("<div>fragment</div>")


def test_parser_error_is_wrapped_in_custom_exception(monkeypatch: pytest.MonkeyPatch) -> None:
    from html_shrinker import core as core_module

    def fake_fromstring(*args: object, **kwargs: object) -> object:
        raise core_module.etree.ParserError("broken html")

    monkeypatch.setattr(core_module.html, "fromstring", fake_fromstring)
    with pytest.raises(InvalidHTMLInputError):
        HTMLShrinker().shrink("<html><body>ok</body></html>")


def test_keep_tag_mode_requires_non_empty_tags() -> None:
    with pytest.raises(ValueError):
        HTMLShrinker(tag_mode="keep", tags=[])


def test_keep_attribute_mode_requires_non_empty_attributes() -> None:
    with pytest.raises(ValueError):
        HTMLShrinker(attribute_mode="keep", attributes=[])
