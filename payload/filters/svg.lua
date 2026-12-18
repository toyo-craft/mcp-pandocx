-- Normalize puml and turn embedded SVG/HTML images into Pandoc images.
local function image(svg, attr)
  if not svg:match('xmlns%s*=') then
    svg = svg:gsub('<svg', '<svg xmlns="http://www.w3.org/2000/svg"', 1)
  end
  local name = 'inline-' .. pandoc.sha1(svg) .. '.svg'
  pandoc.mediabag.insert(name, 'image/svg+xml', svg)
  return pandoc.Image({}, name, '', attr)
end

local function attrs(tag)
  local result = {}
  for key, quote, value in tag:gmatch('([%w_:%-]+)%s*=%s*([\"\'])(.-)%2') do
    result[key:lower()] = value
  end
  for key, value in tag:gmatch('([%w_:%-]+)%s*=%s*([^%s>\"\']+)') do
    if not result[key:lower()] then result[key:lower()] = value:gsub('/$', '') end
  end
  return result
end

local function html_image(tag)
  local a = attrs(tag)
  if not a.src then error('HTML img requires src') end
  local attr = pandoc.Attr()
  for _, key in ipairs({'width', 'height'}) do
    if a[key] then attr.attributes[key] = a[key] end
  end
  return pandoc.Image(a.alt or '', a.src, a.title or '', attr)
end

local function raw_html(text)
  local out = pandoc.List()
  local cursor = 1
  while cursor <= #text do
    local s1, e1 = text:find('<svg[%s>].-</svg%s*>', cursor)
    local s2, e2 = text:find('<img%s.-/?>', cursor)
    local s, e, kind = s1, e1, 'svg'
    if s2 and (not s1 or s2 < s1) then s, e, kind = s2, e2, 'img' end
    if not s then
      if cursor <= #text then out:insert(pandoc.RawInline('html', text:sub(cursor))) end
      break
    end
    if s > cursor then out:insert(pandoc.RawInline('html', text:sub(cursor, s-1))) end
    out:insert(kind == 'svg' and image(text:sub(s,e)) or html_image(text:sub(s,e)))
    cursor = e + 1
  end
  return out
end

-- The Markdown reader can split a raw SVG across RawBlock/Plain/RawBlock.
-- Collect it before the regular element handlers run.
local function collect_blocks(blocks)
  local result, buffer = pandoc.List(), nil
  for _, block in ipairs(blocks) do
    if buffer then
      if block.t == 'RawBlock' then
        buffer = buffer .. block.text
      elseif block.t == 'Plain' or block.t == 'Para' then
        buffer = buffer .. pandoc.write(pandoc.Pandoc{pandoc.Plain(block.content)}, 'html')
      else error('Unsupported block inside SVG: ' .. block.t) end
      if buffer:find('</svg%s*>') then
        result:insert(pandoc.Plain(raw_html(buffer)))
        buffer = nil
      end
    elseif block.t == 'RawBlock' and block.format == 'html'
        and block.text:find('<svg[%s>]') and not block.text:find('</svg%s*>') then
      buffer = block.text
    else result:insert(block) end
  end
  if buffer then error('Unclosed SVG block') end
  return result
end

return {{Pandoc = function(doc) return doc:walk{Blocks = collect_blocks} end}, {
  CodeBlock = function(el)
    for i, class in ipairs(el.classes) do
      if class == 'puml' then el.classes[i] = 'plantuml' end
    end
    if el.classes:includes('svg') then
      return pandoc.Plain{image(el.text, el.attr)}
    end
    return el
  end,
  RawBlock = function(el)
    if el.format == 'html' and (el.text:find('<svg[%s>]') or el.text:find('<img%s')) then
      return pandoc.Plain(raw_html(el.text))
    end
  end,
  Inlines = function(inlines)
    local result, buffer = pandoc.List(), nil
    for _, el in ipairs(inlines) do
      if el.t == 'RawInline' and el.format == 'html' then
        if buffer then
          buffer = buffer .. el.text
          if el.text:find('</svg%s*>') then result:extend(raw_html(buffer)); buffer = nil end
        elseif el.text:find('<svg[%s>]') and not el.text:find('</svg%s*>') then
          buffer = el.text
        elseif el.text:find('<svg[%s>]') or el.text:find('<img%s') then
          result:extend(raw_html(el.text))
        else result:insert(el) end
      elseif buffer then
        -- The reader decodes XML entities in SVG text; re-escape them.
        local value = pandoc.utils.stringify(el)
        buffer = buffer .. value:gsub('&', '&amp;'):gsub('<', '&lt;'):gsub('>', '&gt;')
      else result:insert(el) end
    end
    if buffer then error('Unclosed inline SVG') end
    return result
  end
}}
