# Simulatore balistico — v9.2 (7 dicembre 2026)

## Grafici "a gradini" a distanze brevi

### Sintomo
Con il bersaglio a 10 m la curva Reale/Ideale e perfino la linea di Mira (una retta!)
apparivano come spezzate a gradini; l'asse Y leggeva 1.6 / 1.5 / 1.5 / 1.5 / 1.5 / 1.4 …

### Causa (tre difetti sommati, tutti nella sola rappresentazione)
1. **RK4 adattivo**: il passo cresce fino a dt = 0,02 s → punti distanti fino a 1,15 m, irregolari.
2. **Sottocampionamento**: il grafico teneva 1 punto ogni floor(N/100), con N contato sull'intera
   traiettoria fino a max(distMax, distanza)·1,3 = 78 m. Entro 10 m restavano **15 punti**, in
   x = 0 · 0.06 · 0.14 · 0.28 · 0.47 · 0.76 · 1.20 · 1.86 · 2.85 · 4.00 · 5.15 · 6.29 · 7.43 · 8.57 · 9.71
   (sono esattamente gli spigoli visibili nello screenshot).
3. **Arrotondamento al cm** di ogni quota: a 10 m la freccia scende in tutto ~15 cm.
4. Etichette Y sempre arrotondate al decimo.

Il difetto esisteva anche nelle versioni precedenti; a 40 m non si vedeva (scala di metri, ~35 punti).

### Cosa NON cambia
Impatto, tacche, fori del pettine, tabella stringwalking: usano `interpolateTrajectory` sull'array
completo, mai `chartData`. Nessun numero della simulazione è cambiato.

### Rimedio
- `resampleTrajectory()`: 201 punti a passo uniforme fra 0 e la distanza del bersaglio.
- Quota con **interpolazione di Hermite cubica** (quota + pendenza Vy/Vx agli estremi di ogni passo RK4).
  Verifica contro RK4 a passo fisso 0,1 ms, bersaglio 10 m: errore max **< 0,0001 mm**
  (l'interpolazione lineare darebbe 0,49 mm e lascerebbe gli spigoli).
- Nessun arrotondamento nei dati; si arrotonda solo scrivendo i numeri.
- Etichette assi con decimali dedotti dal passo dei tick (0,02 → 2 decimali; 5 → 0).
- Tick calcolati come k·step (niente accumulo di errore di virgola mobile).
- Tooltip: quote al mm (3 decimali), velocità/energia al decimo.

### Riproducibilità
`python tools/patch_v92.py <sorgente v9.1> <uscita>`, poi `python build.py`.
Ogni sostituzione verifica che l'ancora nel sorgente sia unica.
