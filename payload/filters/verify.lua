-- The upstream diagram filter logs rendering failures and leaves code intact.
-- Reject that incomplete Office output instead of reporting success.
return {{CodeBlock = function(el)
  for _, class in ipairs(el.classes) do
    if class == 'plantuml' or class == 'puml' or class == 'mermaid' or class == 'svg' then
      error('Diagram was not rendered: ' .. class)
    end
  end
end}}
