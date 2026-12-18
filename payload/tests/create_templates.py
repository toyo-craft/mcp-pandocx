"""Create Japanese reference templates from the installed Pandoc defaults."""
from io import BytesIO
from pathlib import Path
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET
import pypandoc

ROOT = Path(__file__).resolve().parents[1]
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
ACCENT = '147D92'

def create():
    for fmt in ('docx', 'pptx'):
        raw = subprocess.check_output([pypandoc.get_pandoc_path(), '--print-default-data-file', 'reference.' + fmt])
        with ZipFile(BytesIO(raw)) as archive:
            files = {name: archive.read(name) for name in archive.namelist()}
        if fmt == 'docx':
            root = ET.fromstring(files['word/styles.xml'])
            for font in root.iter(f'{{{W}}}rFonts'):
                font.set(f'{{{W}}}eastAsia', 'Yu Gothic')
            heading = root.find(f'.//{{{W}}}style[@{{{W}}}styleId="Heading1"]')
            props = heading.find(f'{{{W}}}rPr')
            if props is None:
                props = ET.SubElement(heading, f'{{{W}}}rPr')
            color = props.find(f'{{{W}}}color')
            if color is None:
                color = ET.SubElement(props, f'{{{W}}}color')
            color.set(f'{{{W}}}val', ACCENT)
            color.attrib.pop(f'{{{W}}}themeColor', None)
            files['word/styles.xml'] = ET.tostring(root, xml_declaration=True, encoding='utf-8')
        else:
            for name in list(files):
                if name.startswith('ppt/theme/') and name.endswith('.xml'):
                    root = ET.fromstring(files[name])
                    for font in root.iter(f'{{{A}}}ea'):
                        font.set('typeface', 'Yu Gothic')
                    for font in root.iter(f'{{{A}}}font'):
                        if font.get('script') == 'Jpan':
                            font.set('typeface', 'Yu Gothic')
                    accent = root.find(f'.//{{{A}}}accent1/{{{A}}}srgbClr')
                    if accent is not None:
                        accent.set('val', ACCENT)
                    files[name] = ET.tostring(root, xml_declaration=True, encoding='utf-8')
        path = ROOT / 'templates' / f'japanese-reference.{fmt}'
        with ZipFile(path, 'w', ZIP_DEFLATED) as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        print('Created', path.name)

if __name__ == '__main__':
    create()
