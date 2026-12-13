import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

# PROJECT_ROOT = Path(__file__).resolve().parents[1]
# sys.path.insert(0, str(PROJECT_ROOT / "src"))
from gnomebackground.xml import (
    generate_gnome_slideshow_xml,
    list_picture_files_from_slideshow,
)


def test_generates_gnome_slides_with_loop_and_escaped_paths() -> None:
    images = [Path("/pictures/a & b.jpg"), Path("/pictures/c.png")]
    root = ET.fromstring(generate_gnome_slideshow_xml(images, 60, 2))
    assert root.tag == "background"
    assert [s.findtext("file") for s in root.findall("static")] == list(
        map(str, images)
    )
    assert [s.findtext("duration") for s in root.findall("static")] == ["60", "60"]
    fades = root.findall("transition")
    assert [f.findtext("duration") for f in fades] == ["2", "2"]
    assert [(f.findtext("from"), f.findtext("to")) for f in fades] == [
        (str(images[0]), str(images[1])),
        (str(images[1]), str(images[0])),
    ]


def test_single_image_and_empty_slideshow() -> None:
    root = ET.fromstring(generate_gnome_slideshow_xml([Path("/a.png")], 10, 0))
    assert len(root.findall("static")) == 1
    assert not root.findall("transition")
    with pytest.raises(ValueError):
        generate_gnome_slideshow_xml([], 10, 0)


def test_returns_unique_files_in_document_order(tmp_path: Path) -> None:
    xml_content = """<?xml version='1.0' encoding='utf-8'?>
<slideshow>
    <static>
        <duration>60</duration>
        <file>/pictures/a.jpg</file>
    </static>
    <transition>
        <duration>1.0</duration>
        <from>/pictures/a.jpg</from>
        <to>/pictures/b.jpg</to>
    </transition>
    <static>
        <duration>60</duration>
        <file>/pictures/b.jpg</file>
    </static>
    <transition>
        <duration>1.0</duration>
        <from>/pictures/b.jpg</from>
        <to>/pictures/c.jpg</to>
    </transition>
</slideshow>
"""

    xml_file = tmp_path / "slideshow.xml"
    xml_file.write_text(xml_content, encoding="utf-8")

    result = list_picture_files_from_slideshow(xml_file)

    assert result == [
        Path("/pictures/a.jpg"),
        Path("/pictures/b.jpg"),
        Path("/pictures/c.jpg"),
    ]


def test_returns_empty_list_when_no_picture_tags_exist(tmp_path: Path) -> None:
    xml_content = """<?xml version='1.0' encoding='utf-8'?>
<slideshow>
    <starttime>
        <year>2026</year>
    </starttime>
</slideshow>
"""

    xml_file = tmp_path / "slideshow.xml"
    xml_file.write_text(xml_content, encoding="utf-8")

    result = list_picture_files_from_slideshow(xml_file)

    assert result == []


def test_raises_parse_error_for_invalid_xml(tmp_path: Path) -> None:
    xml_file = tmp_path / "slideshow.xml"
    xml_file.write_text("<slideshow><static>", encoding="utf-8")

    with pytest.raises(ET.ParseError):
        list_picture_files_from_slideshow(xml_file)


def test_raises_file_not_found_for_missing_file() -> None:
    with pytest.raises(FileNotFoundError):
        list_picture_files_from_slideshow("/this/path/does/not/exist/slideshow.xml")
