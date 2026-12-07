#!/usr/bin/env python3
# =============================================================================
# Patch v9.1 -> v9.2 del simulatore balistico (7 dicembre 2026)
# =============================================================================
# Uso:   python tools/patch_v92.py <sorgente v9.1> <uscita>
#        poi: python build.py
#
# Ogni sostituzione verifica che l'ancora nel sorgente sia UNICA (stessa
# disciplina di patch_v91.py): se il sorgente e' cambiato, la patch si ferma
# invece di applicarsi nel posto sbagliato.
#
# COSA CORREGGE: grafici "a gradini" e assi illeggibili a distanze brevi.
# I numeri della simulazione (impatto, tacche, fori, stringwalking) NON cambiano:
# il difetto era solo nella rappresentazione. Dettagli in CHANGELOG_v9.2.md.
# =============================================================================
import sys

src, dst = sys.argv[1], sys.argv[2]
s = open(src, encoding='utf-8').read()


def rep(old, new, count=1):
    global s
    n = s.count(old)
    assert n == count, f"ancora trovata {n} volte (attese {count}):\n{old[:160]}"
    s = s.replace(old, new)


# ---------------------------------------------------------------------------
# 1) Nuove funzioni: ricampionamento uniforme con interpolazione di Hermite
#    (inserite subito dopo interpolateTrajectory, che resta INTATTA)
# ---------------------------------------------------------------------------
ANCHOR_INTERP = '''function interpolateTrajectory(X, Y, targetX) {
    for (let i = 0; i < X.length - 1; i++) {
        if (X[i] <= targetX && X[i+1] >= targetX) {
            const t = (targetX - X[i]) / (X[i+1] - X[i]);
            return Y[i] + t * (Y[i+1] - Y[i]);
        }
    }
    return Y[Y.length - 1];
}
'''
NEW_RESAMPLE = ANCHOR_INTERP + r'''
// =============================================================================
// RICAMPIONAMENTO DELLA TRAIETTORIA PER I GRAFICI — v9.2 (7 dicembre 2026)
// =============================================================================
// IL DIFETTO (osservato il 7/12 col bersaglio a 10 m): la curva "Reale", la
// "Ideale" e perfino la linea di mira, che e' una RETTA, apparivano come
// spezzate a gradini. Tre cause che si sommavano:
//
//   1. L'integratore RK4 e' a passo ADATTIVO: quando l'errore e' piccolo
//      allunga dt fino a 0,02 s. A ~55 m/s due punti consecutivi possono
//      distare piu' di un metro, e con spaziatura irregolare.
//   2. Il grafico teneva un punto ogni floor(N/100), con N contato sull'INTERA
//      traiettoria, integrata fino a maxRange = max(distMax, distanza) x 1,3
//      (78 m se la scala mirino arriva a 60 m). Sui primi 10 m restavano
//      cosi' 10-15 punti.
//   3. Ogni quota veniva arrotondata al CENTIMETRO. A 10 m la freccia scende
//      in tutto ~15 cm: 1 cm e' quasi il 7% dell'asse verticale, quindi la
//      retta di mira diventava una scala.
//   (+ le etichette dell'asse Y arrotondate al decimo: 1,42 / 1,44 / 1,46
//      venivano scritte tutte "1.4" o "1.5" -> vedi SVGChart.)
//
// A 40 m lo stesso difetto c'era ma non si vedeva: la scala verticale e' di
// metri e i punti sono 30-40. E' emerso usando il simulatore a 10 m per
// tarare il pettine di fibre di ArchBB.
//
// NESSUN RISULTATO NUMERICO ERA SBAGLIATO: impatto, tacche e tabelle usano
// interpolateTrajectory sull'array completo, non chartData.
//
// IL RIMEDIO
//   - Campioni a passo UNIFORME in x (CHART_SAMPLES punti fra 0 e xMax),
//     indipendenti dal passo dell'integratore e da distMax.
//   - Quota interpolata con HERMITE CUBICA: fra due punti RK4 consecutivi
//     conosciamo non solo la quota y ma anche la pendenza dy/dx = Vy/Vx.
//     Il polinomio cubico che rispetta quota e pendenza ai due estremi ha
//     errore O(h^4): con h = 1,1 m e curvatura g/v^2 ~ 0,003 1/m e' sotto il
//     micron. L'interpolazione LINEARE avrebbe errore O(h^2) (corda contro
//     arco, ~0,5 mm): accettabile per i numeri, ma la curva resterebbe una
//     spezzata con gli spigoli nei punti RK4.
//   - Velocita' interpolate linearmente: variano lentamente (solo resistenza
//     dell'aria) e il loro errore non si vede.
//   - NESSUN arrotondamento nei dati: si arrotonda solo quando si SCRIVE un
//     numero (etichette, tooltip), mai quando lo si disegna.
// =============================================================================
const CHART_SAMPLES = 200;   // punti per curva: lisci a qualunque distanza, costo trascurabile

// Indice i tale che X[i] <= x < X[i+1] (ricerca binaria: X e' crescente
// perche' Vx > 0 per tutto il volo). Ai bordi restituisce il primo o
// l'ultimo intervallo.
function trajSegmentIndex(X, x) {
    const last = X.length - 1;
    if (x <= X[0]) return 0;
    if (x >= X[last]) return Math.max(0, last - 1);
    let lo = 0, hi = last;
    while (hi - lo > 1) {
        const mid = (lo + hi) >> 1;
        if (X[mid] <= x) lo = mid; else hi = mid;
    }
    return lo;
}

// Quota (Hermite cubica) e velocita' (lineari) della traiettoria in x.
function sampleTrajectoryAt(traj, x) {
    const { X, Y, Vx, Vy } = traj;
    if (X.length < 2) return { y: Y[0], vx: Vx[0], vy: Vy[0] };
    const i = trajSegmentIndex(X, x);
    const h = X[i + 1] - X[i];
    if (!(h > 0)) return { y: Y[i], vx: Vx[i], vy: Vy[i] };
    const t = Math.min(1, Math.max(0, (x - X[i]) / h));   // 0..1 dentro l'intervallo
    // Pendenze dy/dx agli estremi, scalate sulla lunghezza dell'intervallo
    // (forma standard della base di Hermite sul parametro t).
    const m0 = (Vy[i]     / Vx[i])     * h;
    const m1 = (Vy[i + 1] / Vx[i + 1]) * h;
    const t2 = t * t, t3 = t2 * t;
    const y = (2 * t3 - 3 * t2 + 1) * Y[i]
            + (t3 - 2 * t2 + t)     * m0
            + (-2 * t3 + 3 * t2)    * Y[i + 1]
            + (t3 - t2)             * m1;
    return {
        y,
        vx: Vx[i] + t * (Vx[i + 1] - Vx[i]),
        vy: Vy[i] + t * (Vy[i + 1] - Vy[i]),
    };
}

// n+1 ascisse equispaziate fra 0 e xMax (xMax limitato al punto in cui la
// traiettoria finisce, cosi' non si estrapola mai).
function resampleTrajectory(traj, xMax, n = CHART_SAMPLES) {
    const xEnd = Math.min(xMax, traj.X[traj.X.length - 1]);
    const out = [];
    for (let k = 0; k <= n; k++) {
        const x = xEnd * k / n;
        out.push({ x, ...sampleTrajectoryAt(traj, x) });
    }
    return out;
}
'''
rep(ANCHOR_INTERP, NEW_RESAMPLE)

# ---------------------------------------------------------------------------
# 2) Costruzione di chartData: ricampionata, senza arrotondamenti
# ---------------------------------------------------------------------------
OLD_CHART = '''                const chartData = [];
                const step = Math.max(1, Math.floor(trajectory.X.length / 100));
                for (let i = 0; i < trajectory.X.length; i += step) {
                    const x = trajectory.X[i];
                    if (x > targetDistance * 1.05) continue;
                    const yReal = trajectory.Y[i];
                    const ySight = finalLaunchHeight + Math.tan(aimAngle * Math.PI / 180) * x;
                    const yIdeal = interpolateTrajectory(idealTrajectory.X, idealTrajectory.Y, x);
                    const vx = trajectory.Vx[i], vy = trajectory.Vy[i];
                    const vTotal = Math.sqrt(vx * vx + vy * vy);
                    const energyPct = (vTotal * vTotal) / (trajectory.v0 * trajectory.v0) * 100;
                    chartData.push({ x: Math.round(x * 100) / 100, yReal: Math.round(yReal * 100) / 100, yIdeal: Math.round(yIdeal * 100) / 100, ySight: Math.round(ySight * 100) / 100, vTotal: Math.round(vTotal * 10) / 10, vx: Math.round(vx * 10) / 10, vy: Math.round(vy * 10) / 10, energyPct: Math.round(energyPct * 10) / 10 });
                }
'''
NEW_CHART = '''                // v9.2: dati dei grafici ricampionati a passo uniforme fino alla
                // distanza del bersaglio (= xDomain dei grafici, niente polilinee
                // oltre il bordo destro) e SENZA arrotondamenti. Vedi
                // resampleTrajectory() per la storia del difetto "a gradini".
                const tanAim = Math.tan(aimAngle * Math.PI / 180);
                const chartData = resampleTrajectory(trajectory, targetDistance).map(p => {
                    const vTotal = Math.sqrt(p.vx * p.vx + p.vy * p.vy);
                    return {
                        x:         p.x,
                        yReal:     p.y,
                        yIdeal:    sampleTrajectoryAt(idealTrajectory, p.x).y,
                        ySight:    finalLaunchHeight + tanAim * p.x,   // retta: esatta per costruzione
                        vTotal,
                        vx:        p.vx,
                        vy:        p.vy,
                        energyPct: (vTotal * vTotal) / (trajectory.v0 * trajectory.v0) * 100,
                    };
                });
'''
rep(OLD_CHART, NEW_CHART)

# ---------------------------------------------------------------------------
# 3) SVGChart: decimali delle etichette dedotti dal passo dei tick
# ---------------------------------------------------------------------------
rep('''        const ticks = [];
        let tick = Math.ceil(min / step) * step;
        while (tick <= max) {
            ticks.push(Math.round(tick * 1000) / 1000);
            tick += step;
        }
        return ticks;
    }
    const xTicks = generateTicks(xMin, xMax, 8);
    const yTicks = generateTicks(yMin, yMax, 6);
''', '''        const ticks = [];
        // v9.2: tick calcolati come k*step (non per somme successive, che
        // accumulano errore di virgola mobile: 1.4 + 0.02 + 0.02 ... = 1.4600000001)
        const k0 = Math.ceil(min / step - 1e-9);
        for (let k = k0; k * step <= max + step * 1e-9; k++) {
            ticks.push(Math.round(k * step * 1e6) / 1e6);
        }
        ticks.step = step;   // serve a tickDecimals()
        return ticks;
    }
    // v9.2: quante cifre decimali servono per distinguere due tick consecutivi.
    // Prima le etichette Y erano sempre arrotondate al decimo: con passo 0,02 m
    // (bersaglio a 10 m) l'asse leggeva 1.6 / 1.5 / 1.5 / 1.5 / 1.5 / 1.4 ...
    //   passo 0,02 -> 2 decimali | 0,5 -> 1 | 5 -> 0 | 20 -> 0
    function tickDecimals(step) {
        if (!(step > 0)) return 0;
        return Math.max(0, Math.ceil(-Math.log10(step) - 1e-9));
    }
    const xTicks = generateTicks(xMin, xMax, 8);
    const yTicks = generateTicks(yMin, yMax, 6);
    const xDec = tickDecimals(xTicks.step);
    const yDec = tickDecimals(yTicks.step);
    // Tooltip: precisione legata alla grandezza del numero (quote in m al mm,
    // velocita' ed energia al decimo). Prima: 2 decimali fissi -> 1 cm.
    const fmtVal = v => {
        const a = Math.abs(v);
        return a >= 100 ? v.toFixed(0) : a >= 10 ? v.toFixed(1) : v.toFixed(3);
    };
''')

rep('''fontSize: 10, textAnchor: 'middle' }, Math.round(x * 10) / 10)),''',
    '''fontSize: 10, textAnchor: 'middle' }, x.toFixed(xDec))),''')
rep('''fontSize: 10, textAnchor: 'end' }, Math.abs(y) >= 100 ? Math.round(y) : Math.round(y * 10) / 10)),''',
    '''fontSize: 10, textAnchor: 'end' }, y.toFixed(yDec))),''')

# Tooltip: valore x e valori y
rep('''`${xLabelText.split(' ')[0]}: ${Math.round(tooltip.data[xKey] * 100) / 100}`''',
    '''`${xLabelText.split(' ')[0]}: ${tooltip.data[xKey].toFixed(2)}`''')
rep('''e('span', { style: { fontWeight: 'bold', color: colors[idx] } }, Math.round(val * 100) / 100)''',
    '''e('span', { style: { fontWeight: 'bold', color: colors[idx] } }, fmtVal(val))''')

# ---------------------------------------------------------------------------
# 4) Versione nel pie' di pagina
# ---------------------------------------------------------------------------
rep("'Arrow Ballistic Simulator v9.1 • RK4 Adaptive",
    "'Arrow Ballistic Simulator v9.2 • RK4 Adaptive")

open(dst, 'w', encoding='utf-8').write(s)
print(f"OK: {src} -> {dst}")
