"""Add standards-based SVG references and PNG fallbacks to Pandoc Office files."""
import posixpath
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET
import resvg_py

A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
SVG = 'http://schemas.microsoft.com/office/drawing/2016/SVG/main'
CT = 'http://schemas.openxmlformats.org/package/2006/content-types'
SVG_EXT = '{96DAC541-7B7A-43D3-8B79-37D633B846F1}'

def parse(data):
    return ET.fromstring(data, parser=ET.XMLParser(resolve_entities=False, no_network=True))

def serialize(root):
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)

def complete_svg(path):
    path = Path(path)
    with ZipFile(path) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    pngs = {}
    count = 0
    for name in list(files):
        if not name.endswith('.xml') or '/_rels/' in name:
            continue
        directory, base = posixpath.split(name)
        relpath = posixpath.join(directory, '_rels', base + '.rels')
        if relpath not in files or b'blip' not in files[name]:
            continue
        root = parse(files[name])
        rels = parse(files[relpath])
        by_id = {rel.get('Id'): rel for rel in rels}
        changed = False
        for blip in root.iter(f'{{{A}}}blip'):
            svg_blip = blip.find(f'.//{{{SVG}}}svgBlip')
            svg_id = (svg_blip if svg_blip is not None else blip).get(f'{{{R}}}embed')
            rel = by_id.get(svg_id)
            if rel is None or rel.get('TargetMode') == 'External':
                continue
            target = rel.get('Target', '')
            source = posixpath.normpath(posixpath.join(directory, target)).lstrip('/')
            if not source.lower().endswith('.svg'):
                continue
            if svg_blip is not None:
                fallback = by_id.get(blip.get(f'{{{R}}}embed'))
                if fallback is not None and fallback.get('TargetMode') != 'External':
                    existing = posixpath.normpath(posixpath.join(directory, fallback.get('Target', ''))).lstrip('/')
                    if existing.lower().endswith('.png') and existing in files:
                        count += 1
                        continue
            if source not in pngs:
                png_name = source[:-4] + '-fallback.png'
                index = 1
                while png_name in files:
                    png_name = source[:-4] + f'-fallback-{index}.png'
                    index += 1
                files[png_name] = resvg_py.svg_to_bytes(
                    svg_string=files[source].decode('utf-8'),
                    resources_dir=str(path.parent), font_family='Yu Gothic',
                    sans_serif_family='Yu Gothic', zoom=2.0)
                pngs[source] = png_name
            if svg_blip is None:
                extlist = blip.find(f'{{{A}}}extLst')
                if extlist is None:
                    extlist = ET.SubElement(blip, f'{{{A}}}extLst')
                ext = ET.SubElement(extlist, f'{{{A}}}ext', {'uri': SVG_EXT})
                ET.SubElement(ext, f'{{{SVG}}}svgBlip', {f'{{{R}}}embed': svg_id})
            index = len(by_id) + 1
            while f'rId{index}' in by_id:
                index += 1
            fallback_id = f'rId{index}'
            new_rel = ET.SubElement(rels, f'{{{REL}}}Relationship', {
                'Id': fallback_id, 'Type': R + '/image',
                'Target': posixpath.relpath(pngs[source], directory)})
            by_id[fallback_id] = new_rel
            blip.set(f'{{{R}}}embed', fallback_id)
            changed = True
            count += 1
        if changed:
            files[name] = serialize(root)
            files[relpath] = serialize(rels)
    if pngs:
        types = parse(files['[Content_Types].xml'])
        if not any(el.get('Extension') == 'png' for el in types):
            ET.SubElement(types, f'{{{CT}}}Default', {'Extension': 'png', 'ContentType': 'image/png'})
        files['[Content_Types].xml'] = serialize(types)
        temp = path.with_suffix(path.suffix + '.tmp')
        try:
            with ZipFile(temp, 'w', ZIP_DEFLATED) as archive:
                for name, data in files.items():
                    archive.writestr(name, data)
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
    return count
