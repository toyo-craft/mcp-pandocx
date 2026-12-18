"""XLSX-only SVG embedding. Shared Office helpers remain unchanged."""
import hashlib
import posixpath
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET
from office_svg import A, R, REL, SVG, CT, SVG_EXT, parse, serialize

def embed_svg(path, images):
    """images maps SHA256(PNG bytes) to original SVG bytes."""
    path = Path(path)
    with ZipFile(path) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    stored = {}
    count = 0
    for name in list(files):
        if not name.startswith('xl/drawings/drawing') or not name.endswith('.xml'):
            continue
        directory, base = posixpath.split(name)
        relname = posixpath.join(directory, '_rels', base + '.rels')
        if relname not in files:
            continue
        drawing, rels = parse(files[name]), parse(files[relname])
        by_id = {rel.get('Id'): rel for rel in rels}
        changed = False
        for blip in drawing.iter(f'{{{A}}}blip'):
            rel = by_id.get(blip.get(f'{{{R}}}embed'))
            if rel is None or rel.get('TargetMode') == 'External':
                continue
            png = posixpath.normpath(posixpath.join(directory, rel.get('Target', '')))
            svg = images.get(hashlib.sha256(files[png]).hexdigest())
            if svg is None:
                continue
            digest = hashlib.sha256(svg).hexdigest()
            if digest not in stored:
                svgname = f'xl/media/vector-{digest}.svg'
                files[svgname] = svg
                stored[digest] = svgname
            index = len(by_id) + 1
            while f'rId{index}' in by_id:
                index += 1
            rid = f'rId{index}'
            by_id[rid] = ET.SubElement(rels, f'{{{REL}}}Relationship', {
                'Id': rid, 'Type': R + '/image',
                'Target': posixpath.relpath(stored[digest], directory)})
            extlist = blip.find(f'{{{A}}}extLst')
            if extlist is None:
                extlist = ET.SubElement(blip, f'{{{A}}}extLst')
            ext = ET.SubElement(extlist, f'{{{A}}}ext', {'uri': SVG_EXT})
            ET.SubElement(ext, f'{{{SVG}}}svgBlip', {f'{{{R}}}embed': rid}, nsmap={'asvg': SVG})
            changed = True
            count += 1
        if changed:
            files[name], files[relname] = serialize(drawing), serialize(rels)
    if count:
        types = parse(files['[Content_Types].xml'])
        if not any(el.get('Extension') == 'svg' for el in types):
            ET.SubElement(types, f'{{{CT}}}Default', {'Extension': 'svg', 'ContentType': 'image/svg+xml'})
        files['[Content_Types].xml'] = serialize(types)
        with ZipFile(path, 'w', ZIP_DEFLATED) as archive:
            for name, data in files.items():
                archive.writestr(name, data)
    return count
