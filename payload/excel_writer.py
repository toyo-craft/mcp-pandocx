"""Markdown -> Pandoc JSON/media -> editable Excel cells and SVG drawings."""
from io import BytesIO
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import unicodedata
from urllib.parse import urlparse, unquote
import pypandoc
import resvg_py
import xlsxwriter
from mcp.types import TextContent
from excel_svg import embed_svg

ROOT = Path(__file__).resolve().parent

def text(inlines):
    result = []
    for item in inlines:
        kind, value = item['t'], item.get('c')
        if kind == 'Str': result.append(value)
        elif kind in ('Space', 'SoftBreak'): result.append(' ')
        elif kind == 'LineBreak': result.append('\n')
        elif kind in ('Code', 'Math'): result.append(value[1])
        elif kind in ('Link', 'Image'): result.append(text(value[1]))
        elif kind == 'Span': result.append(text(value[1]))
        elif kind == 'Quoted': result.append('「' + text(value[1]) + '」')
        elif kind in ('Emph', 'Strong', 'Strikeout', 'SmallCaps', 'Superscript', 'Subscript', 'Underline'):
            result.append(text(value))
        elif kind == 'Note': result.append(' (' + block_text(value) + ')')
        elif kind == 'RawInline': raise ValueError('Unsupported raw inline markup in XLSX')
    return ''.join(result)

def block_text(blocks):
    result = []
    for block in blocks:
        kind, value = block['t'], block.get('c')
        if kind in ('Plain', 'Para'): result.append(text(value))
        elif kind == 'CodeBlock': result.append(value[1])
        elif kind == 'Header': result.append(text(value[2]))
        elif kind == 'Div': result.append(block_text(value[1]))
        elif kind == 'BlockQuote': result.append(block_text(value))
    return '\n'.join(result)

def inline_objects(inlines, kind):
    for item in inlines:
        if item['t'] == kind:
            yield item
        value = item.get('c')
        if item['t'] in ('Emph', 'Strong', 'Strikeout', 'SmallCaps', 'Superscript', 'Subscript', 'Underline'):
            yield from inline_objects(value, kind)
        elif item['t'] in ('Span', 'Link', 'Quoted'):
            yield from inline_objects(value[1], kind)

def visual_width(value):
    return sum(2 if unicodedata.east_asian_width(c) in ('W', 'F') else 1 for c in value)

class Writer:
    def __init__(self, path, resource_dir):
        self.book = xlsxwriter.Workbook(str(path), {
            'strings_to_formulas': False, 'strings_to_urls': False,
            'strings_to_numbers': False})
        base = {'font_name': 'Yu Gothic', 'font_size': 10, 'text_wrap': True, 'valign': 'top'}
        self.styles = {name: self.book.add_format(dict(base, **extra)) for name, extra in {
            'body': {}, 'title': {'font_size': 14, 'bold': True, 'font_color': '#243746'},
            'section': {'font_size': 12, 'bold': True, 'bg_color': '#E7EDF2'},
            'subheading': {'bold': True},
            'code': {'font_name': 'Consolas', 'bg_color': '#F2F4F6'},
            'cell': {'border': 1, 'border_color': '#D6DCE2'},
            'head': {'border': 1, 'border_color': '#D6DCE2', 'bg_color': '#E7EDF2', 'bold': True},
            'link': {'font_color': '#0563C1', 'underline': True}
        }.items()}
        self.sheet = None
        self.row = 1
        self.names = set()
        self.images = {}
        self.resource_dir = resource_dir

    def new_sheet(self, title):
        clean = re.sub(r'[\[\]:*?/\\\x00-\x1f]', '_', title).strip().strip("'") or 'Sheet1'
        if clean.casefold() == 'history': clean += '_'
        def shorten(value, length):
            return value.encode('utf-16-le')[:length * 2].decode('utf-16-le', errors='ignore')
        name = shorten(clean, 31).strip("'") or 'Sheet1'
        index = 2
        while name.casefold() in self.names:
            suffix = f' ({index})'
            name = shorten(clean, 31 - len(suffix)).strip("'") + suffix
            index += 1
        self.names.add(name.casefold())
        self.sheet = self.book.add_worksheet(name)
        self.sheet.hide_gridlines(2)
        self.sheet.set_column(0, 7, 14)
        self.sheet.set_default_row(15)
        self.sheet.freeze_panes(2, 0)
        self.row = 1

    def ensure(self):
        if self.sheet is None: self.new_sheet('Sheet1')
        if self.row >= 1048575: raise ValueError('Excel worksheet row limit exceeded')

    def line(self, value, style='body', prefix=''):
        self.ensure()
        value = prefix + value
        # Split long text to prevent Excel's cell-length and row-height limits.
        chunks = [value[i:i+600] for i in range(0, len(value), 600)] or ['']
        for chunk in chunks:
            self.ensure()
            self.sheet.merge_range(self.row, 0, self.row, 7, '', self.styles[style])
            self.sheet.write_string(self.row, 0, chunk, self.styles[style])
            lines = sum(max(1, math.ceil(visual_width(line) / 95)) for line in chunk.split('\n'))
            self.sheet.set_row(self.row, min(400, max(23, lines * 16 + 6)))
            self.row += 1

    def image(self, item):
        self.ensure()
        source = item['c'][2][0]
        parsed = urlparse(source)
        if parsed.scheme == 'file':
            source = unquote(parsed.path).lstrip('/') if parsed.netloc == '' else unquote(parsed.path)
        elif parsed.scheme and len(parsed.scheme) != 1:
            raise ValueError('XLSX images must be local files: ' + source)
        path = Path(source)
        if not path.is_absolute(): path = self.resource_dir / path
        if not path.is_file(): raise ValueError('Image not found: ' + str(path))
        raw = path.read_bytes()
        if path.suffix.lower() == '.svg':
            png = resvg_py.svg_to_bytes(svg_string=raw.decode('utf-8-sig'), resources_dir=str(path.parent),
                                       font_family='Yu Gothic', sans_serif_family='Yu Gothic', zoom=2)
            self.images[hashlib.sha256(png).hexdigest()] = raw
        elif path.suffix.lower() == '.png': png = raw
        else: raise ValueError('XLSX image format must be SVG or PNG: ' + str(path))
        width, height = struct.unpack('>II', png[16:24])
        scale = min(1, 800 / width, 600 / height)
        pixels = math.ceil(height * scale)
        self.sheet.insert_image(self.row, 0, 'image.png', {
            'image_data': BytesIO(png), 'x_scale': scale, 'y_scale': scale,
            'object_position': 3, 'description': text(item['c'][1]) or path.stem})
        reserved = math.ceil(pixels / 20) + 1
        for row in range(self.row, self.row + reserved): self.sheet.set_row_pixels(row, 20)
        self.row += reserved

    def paragraph(self, inlines, prefix=''):
        value = text(inlines)
        if value.strip() or prefix: self.line(value, prefix=prefix)
        for link in inline_objects(inlines, 'Link'):
            target = link['c'][2][0]
            label = text(link['c'][1]) or target
            if urlparse(target).scheme.lower() in ('https', 'http', 'mailto'):
                self.ensure()
                if len(target) > 2079: raise ValueError('Excel hyperlink exceeds 2079 characters')
                self.sheet.merge_range(self.row, 0, self.row, 7, '', self.styles['link'])
                self.sheet.write_url(self.row, 0, target, self.styles['link'], label)
                self.sheet.set_row(self.row, 25)
                self.row += 1
            else: self.line(label + ' → ' + target)
        for image in inline_objects(inlines, 'Image'): self.image(image)

    def table(self, value):
        self.ensure()
        # Pandoc Table: attr, caption, colspecs, head, bodies, foot.
        _, caption, specs, head, bodies, foot = value
        if caption[1]: self.blocks(caption[1])
        rows = [(row, True) for row in head[1]]
        for body in bodies:
            rows += [(row, True) for row in body[2]] + [(row, False) for row in body[3]]
        rows += [(row, False) for row in foot[1]]
        columns = max(1, len(specs))
        if columns > 16384: raise ValueError('Excel column limit exceeded')
        self.sheet.set_column(0, columns - 1, min(45, max(14, 110 / columns)))
        start, occupied = self.row, set()
        for offset, (record, header) in enumerate(rows):
            col = 0
            height = 25
            for cell in record[1]:
                while (offset, col) in occupied: col += 1
                _, _, rowspan, colspan, blocks = cell
                value = block_text(blocks)
                if len(value) > 32767: raise ValueError('Excel table cell exceeds 32767 characters')
                if col + colspan > 16384 or start + offset + rowspan > 1048576:
                    raise ValueError('Excel table exceeds worksheet limits')
                style = self.styles['head' if header else 'cell']
                if rowspan > 1 or colspan > 1:
                    self.sheet.merge_range(start+offset, col, start+offset+rowspan-1, col+colspan-1, '', style)
                self.sheet.write_string(start+offset, col, value, style)
                for r in range(offset, offset+rowspan):
                    for c in range(col, col+colspan): occupied.add((r, c))
                height = max(height, min(400, math.ceil(max(1, visual_width(value)) / max(12, 110 / columns * colspan)) * 16 + 6))
                col += colspan
            self.sheet.set_row(start+offset, height)
        self.row += max([len(rows)] + [r+1 for r, c in occupied]) + 1
        # Preserve table images and hyperlink targets in following rows.
        for record, _ in rows:
            for cell in record[1]:
                for block in cell[4]:
                    if block['t'] in ('Plain', 'Para'):
                        for image in inline_objects(block['c'], 'Image'): self.image(image)
                        for link in inline_objects(block['c'], 'Link'):
                            self.paragraph([link])

    def blocks(self, blocks, prefix=''):
        for block in blocks:
            kind, value = block['t'], block.get('c')
            if kind == 'Header':
                level, _, title = value
                if level == 1:
                    self.new_sheet(text(title)); self.line(text(title), 'title')
                else: self.line(text(title), 'section' if level == 2 else 'subheading')
            elif kind in ('Plain', 'Para'):
                self.paragraph(value, prefix); prefix = ''
            elif kind == 'Table': self.table(value)
            elif kind == 'CodeBlock':
                for line in value[1].split('\n'): self.line(line, 'code')
            elif kind in ('BulletList', 'OrderedList'):
                items = value if kind == 'BulletList' else value[1]
                start = 1 if kind == 'BulletList' else value[0][0]
                for i, item in enumerate(items):
                    self.blocks(item, prefix + ('• ' if kind == 'BulletList' else f'{start+i}. '))
            elif kind == 'Div': self.blocks(value[1], prefix)
            elif kind == 'BlockQuote': self.blocks(value, prefix + '┃ ')
            elif kind == 'Figure':
                if value[1][1]: self.blocks(value[1][1])
                self.blocks(value[2])
            elif kind == 'DefinitionList':
                for term, definitions in value:
                    self.line(text(term), 'subheading')
                    for definition in definitions: self.blocks(definition)
            elif kind == 'LineBlock':
                for line in value: self.paragraph(line)
            elif kind == 'HorizontalRule': self.line('────────────────────')
            elif kind in ('Null',): pass
            else: raise ValueError('Unsupported Markdown block in XLSX: ' + kind)

def convert_xlsx(args):
    if args.get('input_format', 'markdown') != 'markdown':
        raise ValueError('XLSX output currently accepts Markdown input only')
    if args.get('reference_doc'):
        raise ValueError('reference_doc is supported for DOCX/PPTX, not XLSX')
    if not args.get('output_file'): raise ValueError('output_file is required for XLSX')
    destination = Path(args['output_file'])
    if not destination.is_absolute() or destination.suffix.lower() != '.xlsx':
        raise ValueError('output_file must be an absolute .xlsx path')
    input_file = Path(args['input_file']).resolve() if args.get('input_file') else None
    if input_file and not input_file.is_file(): raise ValueError('Input file not found: ' + str(input_file))
    if not input_file and 'contents' not in args: raise ValueError('Provide input_file or contents')
    defaults = Path(args.get('defaults_file') or ROOT / 'config' / 'xlsx.yaml').resolve()
    if not defaults.is_file(): raise ValueError('Defaults file not found: ' + str(defaults))
    resource_dir = input_file.parent if input_file else Path.cwd()
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix='pandoc-xlsx-', dir=destination.parent) as work:
            work = Path(work)
            command = [pypandoc.get_pandoc_path(), '--defaults', str(defaults), '--from', 'markdown+raw_html',
                       '--to', 'json', '--extract-media', str(work/'media'),
                       '--resource-path', str(resource_dir), '--fail-if-warnings']
            for filter_path in args.get('filters', []):
                resolved = Path(filter_path).resolve()
                if not resolved.is_file(): raise ValueError('Filter not found: ' + str(resolved))
                command += ['--lua-filter' if resolved.suffix.lower() == '.lua' else '--filter', str(resolved)]
            if input_file: command.append(str(input_file))
            result = subprocess.run(command, input=None if input_file else args['contents'],
                                    capture_output=True, text=True, encoding='utf-8',
                                    timeout=300, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            if result.returncode:
                raise ValueError('Markdown diagram/AST conversion failed: ' + result.stderr[-6000:])
            document = json.loads(result.stdout)
            output = work/destination.name
            writer = Writer(output, resource_dir)
            try:
                writer.blocks(document['blocks'])
                writer.ensure()
            finally:
                writer.book.close()
            count = embed_svg(output, writer.images)
            output.replace(destination)
        return [TextContent(type='text', text=f'File successfully converted and saved to: {destination} (SVG references: {count})')]
    except ValueError: raise
    except Exception as exc:
        raise ValueError('XLSX conversion failed: ' + str(exc)) from exc
