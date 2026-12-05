# Simulatore balistico — v9.1 (5 dicembre 2026)

## 1. Correzione della geometria della tacca sul riser (reversibile)

### L'errore ipotizzato
In v9, `calculateSightProjection()` calcola la quota della tacca sopra l'asse della freccia così:

```
B_v9 = OC − CR · sin α
```

dove OC è la distanza occhio–cocca, CR la distanza cocca–riser e α l'angolo della freccia.

La formula è giusta **solo se la linea occhio→bersaglio è orizzontale**. Ma `generateSightMarks()` mette il bersaglio alla quota della **cocca**. L'occhio sta OC più in alto, quindi la linea di mira scende di un angolo β ≈ OC/d, e la v9 non ne tiene conto.

### La formula v9.1
Si interseca la linea occhio→bersaglio con il piano del riser (perpendicolare all'asse, a distanza CR dalla cocca):

```
B = OC + CR · (T·n − OC) / (T·u)
  = OC − CR · (d·sin α + OC) / (d·cos α)              (bersaglio alla quota della cocca)
  ≈ OC − CR·tan α − CR·OC/d
```

Il termine mancante è **CR·OC/d**. Con OC = 0,12 m e CR = 0,68 m vale:

| d | 10 m | 20 m | 30 m | 50 m | 60 m |
|---|---|---|---|---|---|
| spostamento della tacca | 8,2 mm | 4,1 mm | 2,7 mm | 1,8 mm | 1,6 mm |
| effetto sul bersaglio | ~12 cm | ~12 cm | ~12 cm | ~12 cm | ~12 cm |

L'effetto in angolo vale OC/d, quindi sul bersaglio è circa costante. La scala 10→50 m si accorcia da 43,7 a 37,3 mm.

**Indizio interno:** il punto "Laser 30 m" (già nella v9) usa `OC·d/(CR+d)`, che coincide con la formula v9.1 per α = 0 (11,73 cm contro 11,73 cm). La v9 applicava due geometrie diverse sulla stessa scala.

### Storia del bug (ricostruita il 5/12 dalla copia locale di maggio)
- **Versione del 28/05/2026:** `proj = d·(OC + drop)/(CR + d) − drop`. Sviluppando con drop ≈ d·tan α si ottiene `OC − CR·tan α − CR·OC/d`: il termine dell'occhio **c'era**. Il difetto era un altro: il drop di tutte le distanze veniva dalla traiettoria del bersaglio principale.
- **Versione del 3/09/2026** ("derivazione rigorosa"): una traiettoria ottimale per ogni distanza, che è corretto, ma con la formula `OC − CR·sin α`, e il termine CR·OC/d **è sparito**. Il punto "Laser 30 m", rimasto con la geometria di maggio, è il residuo di quella versione.
- **v9.1:** tiene entrambe le cose giuste, cioè la traiettoria per ogni distanza (settembre) e la linea occhio→bersaglio (maggio), in forma esatta.

### Come tornare indietro
- **Interfaccia:** *Geometria Mirino → Geometria tacca sul riser → Storica v9*.
- **Codice:** `const SIGHT_GEOMETRY_DEFAULT = 'legacy';`. La funzione v9 è conservata intatta in `calculateSightProjectionV9()`.
- **Tracciabilità:** PDF e CSV scrivono la geometria usata, `v9.1 exact` oppure `v9 legacy`.

### Prova di campo che decide
A 10 m, mirando col riferimento indicato dalla v9.1 (per ArchBB: il **centro della vite**), con almeno 10 frecce:
- se la rosata è centrata (~ +2,5 cm), la v9.1 è giusta;
- se è ~14 cm alta, aveva ragione la v9: si torna a `legacy`.

## 2. Pettine di fibre ottiche
Nel pannello *Geometria Mirino* si impostano: quota del centro della vite sopra l'asse della freccia, primo foro sotto la vite, passo, numero di fori e raggio della testa della vite. I default sono quelli di ArchBB assetto v.2: 105 / 8,6 / 3,0 / 13 / 6,25 mm.

Per ogni distanza la tabella, il CSV e il PDF riportano:
- il **foro** da usare, oppure **VITE** o **fuori**;
- l'**impatto previsto** in cm, con + = alto, dovuto all'arrotondamento al foro più vicino.

Nel PDF il pettine è disegnato **in scala 1:1** accanto alla scala, con i fori usati pieni.

## 3. Varie
- PDF: "v₀" scritto come `V0` (Helvetica di jsPDF non ha il pedice e stampava "v €").
- Piè di pagina: v9.1.

## Note per l'uso con ArchBB
- Spuntare **"Usa v₀ misurata"** (58 m/s col cronografo). Di default il simulatore usa la V₀ del modello d'arco (54 m/s), e i fori cambiano: per esempio a 50 m foro 10 invece di 13.
- La patch è riproducibile: `python tools/patch_v91.py <sorgente v9> <uscita>`, poi `python build.py`. Ogni sostituzione verifica che l'ancora nel sorgente sia unica.
