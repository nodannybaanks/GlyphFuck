# GlyphFuck - OPENISY Logo
# Deterministic ASCII art with explicit geometry

canvas 48 7 fill " "

# Glyph definitions with explicit geometry
glyph O 6 5
  box 0 0 6 5 "#"
  fill 1 1 4 3 " "
end

glyph P 5 5
  line 0 0 0 4 "#"
  line 0 0 3 0 "#"
  line 3 0 3 2 "#"
  line 0 2 3 2 "#"
  line 3 2 3 4 " "
end

glyph E 5 5
  line 0 0 4 0 "#"
  line 0 0 0 4 "#"
  line 0 2 3 2 "#"
  line 0 4 4 4 "#"
end

glyph N 5 5
  line 0 0 0 4 "#"
  line 0 4 4 0 "#"
  line 4 0 4 4 "#"
end

glyph I 3 5
  line 0 0 2 0 "#"
  line 1 0 1 4 "#"
  line 0 4 2 4 "#"
end

glyph S 5 5
  line 4 0 0 0 "#"
  line 0 0 0 2 "#"
  line 0 2 4 2 "#"
  line 4 2 4 4 "#"
  line 4 4 0 4 "#"
end

glyph Y 5 5
  line 0 0 2 2 "#"
  line 4 0 2 2 "#"
  line 2 2 2 4 "#"
end

# Compose OPENISY with proper spacing
# O(6) + P(5) + E(5) + N(5) + I(3) + S(5) + Y(5) + spacing
text "OPENISY" at 0 1 anchor top_left spacing 1

# Expectations for validation
expect width 48
expect height 7
expect text "OPENISY"
expect no_overlap
expect glyphs_distinct I S Y

render