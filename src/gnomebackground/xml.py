import xml.etree.ElementTree as ET
from pathlib import Path


def generate_gnome_slideshow_xml(
    images: list[Path], duration: float, transition: float = 0
) -> str:
    """Generate a GNOME background slideshow in the supplied image order."""
    if not images:
        raise ValueError("A slideshow requires at least one image")
    if duration <= 0 or transition < 0:
        raise ValueError("Hold time must be positive and transition non-negative")

    root = ET.Element("background")
    for index, image in enumerate(images):
        static = ET.SubElement(root, "static")
        ET.SubElement(static, "duration").text = str(duration)
        ET.SubElement(static, "file").text = str(image)
        if len(images) > 1:
            fade = ET.SubElement(root, "transition")
            ET.SubElement(fade, "duration").text = str(transition)
            ET.SubElement(fade, "from").text = str(image)
            ET.SubElement(fade, "to").text = str(images[(index + 1) % len(images)])
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode", xml_declaration=True) + "\n"


def list_picture_files_from_slideshow(xml_filename: str | Path) -> list[Path]:
    """Return unique picture paths in document order."""
    root = ET.parse(xml_filename).getroot()
    files: list[Path] = []
    seen: set[Path] = set()
    for elem in root.iter():
        if elem.tag.rsplit("}", 1)[-1] not in {"file", "from", "to"} or not elem.text:
            continue
        path = Path(elem.text.strip())
        if path not in seen:
            files.append(path)
            seen.add(path)
    return files
