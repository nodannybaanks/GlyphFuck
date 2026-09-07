# GlyphFuck - Architecture Diagram
# Demonstrating non-typographic geometric capabilities

canvas 60 12 fill " "

# Boxes for components
box 2 1 12 3 "#"
box 22 1 12 3 "#"
box 42 1 12 3 "#"
box 2 7 12 3 "#"
box 22 7 12 3 "#"
box 42 7 12 3 "#"

# Labels centered inside boxes
text "PARSER" at 8 2 anchor center
text "IR" at 28 2 anchor center
text "RENDERER" at 48 2 anchor center
text "VALIDATOR" at 8 8 anchor center
text "CLI" at 28 8 anchor center
text "TESTS" at 48 8 anchor center

# Connections
line 14 2 21 2 ">"
line 34 2 41 2 ">"
line 8 4 8 6 "|"
line 28 4 28 6 "|"
line 48 4 48 6 "|"
line 14 8 21 8 ">"
line 34 8 41 8 ">"

# Connection labels live outside component boxes
text "parses" at 18 0 anchor center
text "lowers" at 38 0 anchor center
text "validates" at 9 5
text "invokes" at 29 5

expect width 60
expect height 12
expect text "PARSER"
expect text "IR"
expect text "RENDERER"
expect no_overlap
expect bounds

render
