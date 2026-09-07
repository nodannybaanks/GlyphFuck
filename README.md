# GlyphFuck

**DSL geometrico ASCII determinista — intencion explicita, rendering reproducible, validacion estructural.**

GlyphFuck existe para casos donde un modelo o humano puede describir que debe contener un artefacto ASCII pero la generacion caracter por caracter directa es fragil. El DSL hace la geometria explicita; el renderer no adivina.

```text
intencion
  ↓
fuente GlyphFuck
  ↓
parser / AST
  ↓
renderer determinista
  ↓
canvas de texto rectangular exacto
  ↓
validacion estructural
```

## Quickstart

```bash
python -m pip install -e ".[dev]"
glyphfuck render examples/openisy.gf
glyphfuck check examples/openisy.gf
```

Tambien puedes invocar el paquete directamente:

```bash
python -m glyphfuck render examples/diagram.gf
```

## Ejemplo pequeno

```glyphfuck
canvas 16 5 fill " "

glyph I 3 5
  line 0 0 2 0 "#"
  line 1 0 1 4 "#"
  line 0 4 2 4 "#"
end

text "III" at 0 0 spacing 1
expect text "III"
render
```

`expect text` es una **verificacion de composicion logica**: verifica que el programa contiene el placement de texto solicitado. No busca la cadena fuente literal en el raster, porque los glyphs definidos renderizan como geometria, no como sus nombres.

## Sintaxis central

```text
canvas WIDTH HEIGHT [fill "c"]

glyph NAME WIDTH HEIGHT [anchor top_left|center|baseline_left]
  point X Y ["c"]
  line X1 Y1 X2 Y2 ["c"]
  box X Y WIDTH HEIGHT ["c"]
  fill X Y WIDTH HEIGHT "c"
end

# Despues de que NAME ha sido definido, la sintaxis historica de placement es:
glyph NAME X Y [anchor top_left|center|baseline_left]

point X Y ["c"]
line X1 Y1 X2 Y2 ["c"]
box X Y WIDTH HEIGHT ["c"]
fill X Y WIDTH HEIGHT "c"
text "STRING" [at] X Y [anchor ...] [spacing N]

shift DX DY
mirror_x [AXIS]
mirror_y [AXIS]
rotate_90

expect width N
expect height N
expect text "STRING"
expect no_overlap
expect glyphs_distinct A B [C ...]
expect bounds

render
```

Las coordenadas y valores de shift pueden ser negativos; el dibujado se recorta a menos que `expect bounds` haga del recorte un contrato fallido. Los caracteres de draw/fill deben ser exactamente un caracter Unicode imprimible.

### Ambiguedad historica de `glyph`

GlyphFuck 0.1 usaba la misma palabra para definiciones y placements. La version 0.1.1 preserva esa sintaxis sin adivinar:

- el primer `glyph A ...` define `A` y debe terminar con `end`;
- despues de que `A` existe, `glyph A X Y` lo ubica;
- el placement forward y la redefinicion de glyphs se rechazan intencionalmente.

Esto mantiene los archivos viejos funcionando mientras previene que el parser consuma el resto de un archivo buscando un `end` faltante.

## Anclas

- `top_left`: `(x, y)` es la esquina superior izquierda del objeto.
- `center`: `(x, y)` es el centro del footprint raster del objeto.
- `baseline_left`: `x` es el borde izquierdo e `y` es la fila base.

Para texto plain, los caracteres son contiguos. `spacing N` se aplica entre glyphs geometricos definidos.

## Expectativas

`expect width N` y `expect height N` verifican las dimensiones finales del canvas renderizado (por lo tanto transformaciones como `rotate_90` importan).

`expect text "..."` verifica la operacion logica `text`, no un substring literal en un raster geometrico.

`expect glyphs_distinct ...` rasteriza las definiciones de glyphs y falla cuando dos tienen geometria y dimensiones identicas.

`expect no_overlap` verifica colisiones entre placements semanticos `text`/`glyph`. La geometria primitiva como flechas tocando bordes de box se excluye deliberadamente; esos contactos suelen ser intencionales.

`expect bounds` promueve cualquier riesgo de clipping en espacio fuente a error. Sin el contrato, el clipping sigue siendo determinista y se reporta como warning por `check`.

## CLI

```bash
glyphfuck render FILE.gf
glyphfuck render FILE.gf -o output.txt
glyphfuck check FILE.gf
glyphfuck ast FILE.gf
glyphfuck glyphs FILE.gf
glyphfuck fmt FILE.gf
glyphfuck fmt FILE.gf --write
glyphfuck --version
```

`fmt` es conservador en 0.1.1: valida la fuente, normaliza finales de linea y elimina espacios trailing. No reescribe la estructura del AST.

## Ejemplos incluidos

### OPENISY

`examples/openisy.gf` define glyphs geometricos para `OPENISY`, los compone y valida size, texto logico, no-overlap y geometria distinta de `I/S/Y`.

```bash
glyphfuck render examples/openisy.gf
glyphfuck check examples/openisy.gf
```

### Diagrama de arquitectura

`examples/diagram.gf` demuestra boxes, labels, conectores, anclas y validacion de bounds.

```bash
glyphfuck render examples/diagram.gf
glyphfuck check examples/diagram.gf
```

## Desarrollo

```bash
python -m pip install -e ".[dev]"
pytest -q
```

El paquete 0.1.1 incluye una suite de regresion que cubre ambiguedad del parser, semantica de fill, rendering de glyphs, anclas, transformaciones, clipping, expectativas de texto logico, distinctness, overlap, examples y output determinista.

## Limite de diseno

GlyphFuck **no** pretende juzgar si el arte ASCII es esteticamente bueno o semanticamente reconocible a un humano. Proporciona geometria determinista y contratos estructurales explicitos que un humano, modelo, snapshot test, sistema OCR u otro evaluador pueden inspeccionar.

## Licencia

MIT
