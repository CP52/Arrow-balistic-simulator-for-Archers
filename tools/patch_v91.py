#!/usr/bin/env python3
# Patch v9 -> v9.1 del simulatore. Ogni sostituzione verifica che l'ancora sia UNICA.
import sys, re
src, dst = sys.argv[1], sys.argv[2]
s = open(src, encoding='utf-8').read()

def rep(old, new, count=1):
    global s
    n = s.count(old)
    assert n == count, f"ancora trovata {n} volte (attese {count}):\n{old[:120]}"
    s = s.replace(old, new)

# ---------------------------------------------------------------------------
# 1) FISICA: calculateSightProjection -> versione storica + esatta + selettore
# ---------------------------------------------------------------------------
start = s.index('function calculateSightProjection(distance, dropM, params, aimAngleDeg) {')
end = s.index('function generateSightMarks(')
assert s.count('function calculateSightProjection(') == 1
NEW_PROJ = r'''// =============================================================================
// PROIEZIONE DELLA TACCA SUL RISER — v9.1 (5 dicembre 2026)
// =============================================================================
// COSA E' CAMBIATO E PERCHE' (leggere prima di toccare)
//
// Fino alla v9 la tacca era calcolata come
//
//     B_v9 = OC - CR * sin(alfa)                                        [v9]
//
//   OC   = occhio-cocca (perpendicolare all'asse freccia), default 0,12 m
//   CR   = cocca-riser lungo l'asse freccia, default 0,68 m
//   alfa = angolo della freccia sull'orizzontale (dall'RK4)
//
// Quella formula viene dal triangolo "occhio - cocca - punto F in cui la linea
// visiva incrocia l'asse freccia" con A = OC / sin(alfa): e' corretta SOLO se
// la linea occhio->bersaglio e' ORIZZONTALE. Ma generateSightMarks() mette il
// bersaglio alla quota della COCCA (targetHeight = launchHeightNeutral): l'occhio
// sta OC piu' in alto, quindi la linea di mira SCENDE verso il bersaglio di un
// angolo beta ~ OC/d. La v9 ignorava beta.
//
// DERIVAZIONE ESATTA (riferimento solidale alla freccia, origine nella cocca)
//   u = ( cos a,  sin a)    versore dell'asse freccia
//   n = (-sin a,  cos a)    normale "verso l'alto" (dove sta l'occhio)
//   E = OC * n              occhio
//   T = (d, dy)             bersaglio; dy = quota bersaglio - quota cocca (qui 0)
//   Piano del riser: i punti P con P.u = CR.
//   Linea di mira: P(t) = E + t (T - E). Poiche' E.u = 0:  t = CR / (T.u)
//   Quota della tacca sopra l'asse:  B = P.n = OC + t (T.n - OC)
//
//     B = OC + CR * (T.n - OC) / (T.u)
//       con T.u = d cos a + dy sin a ,  T.n = -d sin a + dy cos a
//
//   Con dy = 0:   B = OC - CR (d sin a + OC) / (d cos a)
//               ~ OC - CR tan a - CR*OC/d                               [v9.1]
//
// Il termine che mancava e' CR*OC/d (tan vs sin conta < 0,1 mm). Con i default
// (OC 0,12; CR 0,68) vale: 10 m -> 8,2 mm | 20 m -> 4,1 | 30 m -> 2,7 |
// 50 m -> 1,8 | 60 m -> 1,6. In angolo: CR*OC/d / CR = OC/d, cioe' 0,69 gradi a
// 10 m: circa 12 cm sul bersaglio. La scala 10->50 m si accorcia da 43,7 a 37,3 mm.
//
// INDIZIO INTERNO: il punto "Laser 30 m" di SightScaleViz e del PDF usa gia'
// OC*d/(CR+d), cioe' la linea occhio->bersaglio con alfa = 0. Fino alla v9 il
// simulatore applicava dunque due geometrie diverse sulla stessa scala.
//
// REVERSIBILITA' ("errore sull'errore")
//   - La formula v9 resta qui SOTTO, intatta, in calculateSightProjectionV9().
//   - Dal pannello "Mirino" si sceglie la geometria (Esatta / Storica v9). Il
//     default e' SIGHT_GEOMETRY_DEFAULT: per tornare alla v9 su tutto basta
//     metterlo a 'legacy'. Il PDF e il CSV scrivono la geometria usata, quindi
//     ogni stampa resta tracciabile.
//   - PROVA DI CAMPO CHE DECIDE: a 10 m, mirando col riferimento che la v9.1
//     mette a 10 m, la rosata deve centrare. Se invece centra il riferimento
//     della v9 (circa 8 mm piu' in alto sul riser con i default), aveva ragione
//     la v9 e si torna a 'legacy'. Lo scarto atteso fra le due e' circa 12 cm
//     a 10 m, molto sopra l'errore della media di 10 frecce.
// =============================================================================
const SIGHT_GEOMETRY_DEFAULT = 'exact';   // 'exact' (v9.1) | 'legacy' (v9)

function calculateSightProjectionV9(distance, dropM, params, aimAngleDeg) {
    // Formula storica v9, invariata (linea di mira orizzontale). Vedi sopra.
    const OC = params.eyeToNock;
    const CR = params.nockToRiser;
    const sinAlfa = aimAngleDeg !== undefined
        ? Math.sin(aimAngleDeg * Math.PI / 180)
        : Math.sin(Math.atan2(dropM, distance));
    const B = OC - CR * sinAlfa;
    return B * 100.0;  // cm sopra l'asse freccia
}

function calculateSightProjectionExact(distance, dropM, params, aimAngleDeg, dyTarget = 0) {
    // Geometria esatta v9.1: intersezione della linea occhio->bersaglio col
    // piano del riser (perpendicolare all'asse freccia, a CR dalla cocca).
    const OC = params.eyeToNock;
    const CR = params.nockToRiser;
    const a = aimAngleDeg !== undefined
        ? aimAngleDeg * Math.PI / 180
        : Math.atan2(dropM, distance);
    const Tu = distance * Math.cos(a) + dyTarget * Math.sin(a);
    const Tn = -distance * Math.sin(a) + dyTarget * Math.cos(a);
    const B = OC + CR * (Tn - OC) / Tu;
    return B * 100.0;  // cm sopra l'asse freccia
}

function calculateSightProjection(distance, dropM, params, aimAngleDeg) {
    // Selettore: stessa firma della v9, chi la chiama non cambia.
    const geom = params.sightGeometry || SIGHT_GEOMETRY_DEFAULT;
    return geom === 'legacy'
        ? calculateSightProjectionV9(distance, dropM, params, aimAngleDeg)
        : calculateSightProjectionExact(distance, dropM, params, aimAngleDeg, 0);
}

// =============================================================================
// PETTINE DI FIBRE OTTICHE (v9.1) — da quota della tacca a numero di foro
// =============================================================================
// Una piastra con fori a passo fisso (ArchBB assetto v.2: 13 fori, passo 3 mm,
// primo foro 8,6 mm sotto il centro della vite di fissaggio). Tutte le quote
// sono in mm SOPRA L'ASSE FRECCIA, misurate al riser, come projectionCm.
//
//   quota del foro k (1 = il piu' vicino alla vite):
//        q_k = quotaVite - (primoForo + passo * (k - 1))
//
// Per ogni tacca si sceglie il foro piu' vicino. Il "residuo" e' la tacca meno
// il foro: positivo = il foro sta SOTTO la tacca giusta. Mettendo quel foro sul
// bersaglio la freccia si alza di residuo/CR radianti, quindi l'impatto atteso
// e' (+ = alto):
//        dImpatto [cm] = residuo [m] / CR * d * 100
// Se la tacca cade sulla testa della vite (|tacca - vite| <= raggio vite), il
// riferimento e' la vite stessa: si riporta lo scarto dal suo CENTRO.
// Questa funzione e' pura e non tocca la fisica: si ricalcola dal rendering,
// senza rilanciare la simulazione.
function assignCombHoles(sightMarks, comb, nockToRiser) {
    if (!comb || !comb.enabled || !sightMarks) return null;
    const CR = nockToRiser;
    const q1 = comb.screwHeightMm - comb.firstOffsetMm;
    return sightMarks.map(m => {
        const q = m.projectionCm * 10;                       // mm sopra asse
        const impactCm = (resMm) => resMm / 1000 / CR * m.distance * 100;
        const dScrew = q - comb.screwHeightMm;
        if (Math.abs(dScrew) <= comb.screwRadiusMm) {
            return { distance: m.distance, markMm: q, status: 'screw', hole: null,
                     residualMm: dScrew, impactCm: impactCm(dScrew) };
        }
        const k = Math.round(1 + (q1 - q) / comb.pitchMm);
        if (k < 1 || k > comb.count) {
            return { distance: m.distance, markMm: q, status: 'out', hole: null,
                     residualMm: null, impactCm: null };
        }
        const qk = q1 - comb.pitchMm * (k - 1);
        const res = q - qk;
        return { distance: m.distance, markMm: q, status: 'hole', hole: k,
                 residualMm: res, impactCm: impactCm(res) };
    });
}
'''
s = s[:start] + NEW_PROJ + s[end:]

# ---------------------------------------------------------------------------
# 2) STATO React: geometria e pettine
# ---------------------------------------------------------------------------
rep("    const [distStep, setDistStep] = useState(5);\n",
    "    const [distStep, setDistStep] = useState(5);\n"
    "    // v9.1 — geometria della proiezione e pettine di fibre (ArchBB assetto v.2)\n"
    "    const [sightGeometry, setSightGeometry] = useState(SIGHT_GEOMETRY_DEFAULT);\n"
    "    const [combEnabled, setCombEnabled] = useState(true);\n"
    "    const [combScrewHeightMm, setCombScrewHeightMm] = useState(105);\n"
    "    const [combFirstOffsetMm, setCombFirstOffsetMm] = useState(8.6);\n"
    "    const [combPitchMm, setCombPitchMm] = useState(3.0);\n"
    "    const [combCount, setCombCount] = useState(13);\n"
    "    const [combScrewRadiusMm, setCombScrewRadiusMm] = useState(6.25);\n")

# geometria dentro i parametri della simulazione
rep("                    airPressure, humidity, altitude, eyeToNock, nockToRiser, nockingOffset,\n                    anchorLength, pelvisHeight\n",
    "                    airPressure, humidity, altitude, eyeToNock, nockToRiser, nockingOffset,\n                    anchorLength, pelvisHeight, sightGeometry\n")
rep("usePosturalCorrection, distMin, distMax, distStep]);",
    "usePosturalCorrection, distMin, distMax, distStep, sightGeometry]);")

# risultati del pettine, calcolati al volo (memo) dopo la simulazione
rep("    const imperialChartData = useMemo(() => {",
    "    // v9.1 — fori del pettine per ogni tacca (puro, non rilancia la fisica)\n"
    "    const combParams = useMemo(() => ({ enabled: combEnabled, screwHeightMm: combScrewHeightMm, firstOffsetMm: combFirstOffsetMm,\n"
    "        pitchMm: combPitchMm, count: Math.max(1, Math.round(combCount)), screwRadiusMm: combScrewRadiusMm }),\n"
    "        [combEnabled, combScrewHeightMm, combFirstOffsetMm, combPitchMm, combCount, combScrewRadiusMm]);\n"
    "    const combRows = useMemo(() => assignCombHoles(results?.sightMarks, combParams, nockToRiser),\n"
    "        [results, combParams, nockToRiser]);\n"
    "    const combCell = (r) => !r ? '' : r.status === 'screw' ? t('onScrew') : r.status === 'out' ? t('outOfComb') : String(r.hole);\n"
    "    const combImpact = (r) => (!r || r.impactCm === null) ? '-' : (r.impactCm >= 0 ? '+' : '') + r.impactCm.toFixed(1);\n"
    "    const geomName = sightGeometry === 'legacy' ? 'v9 legacy' : 'v9.1 exact';\n\n"
    "    const imperialChartData = useMemo(() => {")

# ---------------------------------------------------------------------------
# 3) UI: pannello Mirino
# ---------------------------------------------------------------------------
rep("""                            e(InputFieldWithUnits, { labelKey: 'stepLabel', valueMetric: distStep, onChange: setDistStep, min: 1, max: 10, step: 1, quantity: 'distance' })
                        )
                    )""",
"""                            e(InputFieldWithUnits, { labelKey: 'stepLabel', valueMetric: distStep, onChange: setDistStep, min: 1, max: 10, step: 1, quantity: 'distance' })
                        ),
                        // v9.1 — geometria della proiezione (reversibile) e pettine di fibre
                        e('div', { className: 'v91-box' },
                            e(SelectField, { labelKey: 'sightGeometryLabel', value: sightGeometry, onChange: setSightGeometry,
                                options: ['exact', 'legacy'], displayMap: { exact: t('geomExact'), legacy: t('geomLegacy') } }),
                            e('div', { className: 'checkbox-group' },
                                e('input', { type: 'checkbox', checked: combEnabled, onChange: ev => setCombEnabled(ev.target.checked) }),
                                e('span', { className: 'label' }, t('combEnable'))),
                            combEnabled && e('div', { className: 'inner-grid-2', style: { marginTop: '8px' } },
                                e(InputFieldWithUnits, { labelKey: 'combScrewLabel', valueMetric: combScrewHeightMm, onChange: setCombScrewHeightMm, min: 0, max: 300, step: 0.5, quantity: null }),
                                e(InputFieldWithUnits, { labelKey: 'combFirstLabel', valueMetric: combFirstOffsetMm, onChange: setCombFirstOffsetMm, min: 0, max: 100, step: 0.1, quantity: null }),
                                e(InputFieldWithUnits, { labelKey: 'combPitchLabel', valueMetric: combPitchMm, onChange: setCombPitchMm, min: 0.5, max: 20, step: 0.1, quantity: null }),
                                e(InputFieldWithUnits, { labelKey: 'combCountLabel', valueMetric: combCount, onChange: setCombCount, min: 1, max: 60, step: 1, quantity: null }),
                                e(InputFieldWithUnits, { labelKey: 'combScrewRadiusLabel', valueMetric: combScrewRadiusMm, onChange: setCombScrewRadiusMm, min: 0, max: 20, step: 0.25, quantity: null })
                            )
                        )
                    )""")

# CSS del riquadro v9.1
rep("        .checkbox-group { display: flex; align-items: center; gap: 8px; margin-top: 8px; }\n",
    "        .checkbox-group { display: flex; align-items: center; gap: 8px; margin-top: 8px; }\n"
    "        .v91-box { margin-top: 12px; padding: 10px 12px; border-radius: 10px; border: 1px dashed rgba(99,102,241,0.55); background: rgba(99,102,241,0.06); }\n"
    "        .comb-cell { font-variant-numeric: tabular-nums; font-weight: 600; color: #6366f1; }\n"
    "        .geom-badge { display: inline-block; margin-left: 8px; padding: 2px 8px; border-radius: 999px; font-size: 0.7rem; background: rgba(99,102,241,0.15); color: #6366f1; vertical-align: middle; }\n")

# ---------------------------------------------------------------------------
# 4) Tabella mirino a schermo: colonne Foro e Impatto
# ---------------------------------------------------------------------------
rep("""                                e('h3', null, t('tabSight')),""",
    """                                e('h3', null, t('tabSight'), e('span', { className: 'geom-badge' }, geomName)),""")
rep("""                                            e('th', { className: 'table-text' }, `${t('velocityHeader')} (${unitSystem === 'metric' ? 'm/s' : 'ft/s'})`)
                                        )),""",
"""                                            e('th', { className: 'table-text' }, `${t('velocityHeader')} (${unitSystem === 'metric' ? 'm/s' : 'ft/s'})`),
                                            combRows && e('th', { className: 'table-text' }, t('holeHeader')),
                                            combRows && e('th', { className: 'table-text' }, t('impactHeader'))
                                        )),""")
rep("""                                                e('td', { className: 'table-text' }, vel.toFixed(1))
                                            );""",
"""                                                e('td', { className: 'table-text' }, vel.toFixed(1)),
                                                combRows && e('td', { className: 'table-text comb-cell' }, combCell(combRows[i])),
                                                combRows && e('td', { className: 'table-text' }, combImpact(combRows[i]))
                                            );""")

# ---------------------------------------------------------------------------
# 5) CSV: geometria in testa e colonne del pettine
# ---------------------------------------------------------------------------
rep("""        let csv = `${t('distHeader')} (${unitSystem === 'metric' ? 'm' : 'yd'}),""",
    """        let csv = `# geometry: ${geomName}\\n` + `${t('distHeader')} (${unitSystem === 'metric' ? 'm' : 'yd'}),""")
rep("""(${unitSystem === 'metric' ? 'm/s' : 'ft/s'})\\n`;
        results.sightMarks.forEach(m => {""",
    """(${unitSystem === 'metric' ? 'm/s' : 'ft/s'})${combRows ? `,${t('holeHeader')},${t('impactHeader')}` : ''}\\n`;
        results.sightMarks.forEach((m, i) => {""")
rep("""            csv += `${dist.toFixed(1)},${drop.toFixed(1)},${proj.toFixed(1)},${energy.toFixed(1)},${vel.toFixed(1)}\\n`;
        });
        setCsvContent(csv);""",
    """            csv += `${dist.toFixed(1)},${drop.toFixed(1)},${proj.toFixed(1)},${energy.toFixed(1)},${vel.toFixed(1)}${combRows ? `,${combCell(combRows[i])},${combImpact(combRows[i])}` : ''}\\n`;
        });
        setCsvContent(csv);""")
rep("    }, [results, unitSystem, t]);\n\n    const downloadCSV",
    "    }, [results, unitSystem, t, combRows, geomName]);\n\n    const downloadCSV")

# ---------------------------------------------------------------------------
# 6) PDF: geometria nell'intestazione, colonna Foro, pettine 1:1 sulla scala
# ---------------------------------------------------------------------------
rep("""        doc.setFontSize(8); doc.text(`Generated on ${today}`, pageWidth / 2, 34, { align: 'center' });""",
    """        doc.setFontSize(8); doc.text(`Generated on ${today}  |  Sight geometry: ${geomName}  |  Simulator v9.1`, pageWidth / 2, 34, { align: 'center' });""")
rep("""        const colWidth = (pageWidth - 2 * margin) / 5;""",
    """        const nCols = combRows ? 7 : 5;   // v9.1: + Foro, + Impatto se il pettine e' attivo
        const colWidth = (pageWidth - 2 * margin) / nCols;""")
rep("""        doc.text(t('velocityHeader'), margin + colWidth*4.5, y, { align: 'center' });
        y += 3;""",
    """        doc.text(t('velocityHeader'), margin + colWidth*4.5, y, { align: 'center' });
        if (combRows) {
            doc.text(t('holeHeader'), margin + colWidth*5.5, y, { align: 'center' });
            doc.text(t('impactHeaderPdf'), margin + colWidth*6.5, y, { align: 'center' });
        }
        y += 3;""")
rep("""            doc.text(vel.toFixed(1), margin + colWidth*4.5, y, { align: 'center' });
            if (m.distance === targetDistance) doc.setFont('helvetica', 'normal');""",
    """            doc.text(vel.toFixed(1), margin + colWidth*4.5, y, { align: 'center' });
            if (combRows) {
                doc.text(combCell(combRows[i]), margin + colWidth*5.5, y, { align: 'center' });
                doc.text(combImpact(combRows[i]), margin + colWidth*6.5, y, { align: 'center' });
            }
            if (m.distance === targetDistance) doc.setFont('helvetica', 'normal');""")
# pettine disegnato in scala 1:1 accanto alla scala (solo metrico: le quote sono in mm)
rep("""        const laserDist = 30;
        const laserProjM = laserDist * eyeToNock / (nockToRiser + laserDist);
        let laserProjCm = laserProjM * 100;
        if (unitSystem === 'imperial') laserProjCm = conversions.drop_to_imperial(laserProjCm);
        const laserY = toY(laserProjCm);""",
"""        // v9.1 — pettine e vite in scala 1:1 (1 cm di quota = 10 mm di carta):
        // si appoggia la stampa sulla piastra e i fori pieni sono quelli da usare.
        if (combRows && unitSystem === 'metric') {
            const combX = scaleX - 22;
            const used = new Set(combRows.filter(r => r.status === 'hole').map(r => r.hole));
            doc.setDrawColor(90, 90, 90); doc.setLineWidth(0.2);
            doc.circle(combX, toY(combScrewHeightMm / 10), combScrewRadiusMm, 'S');
            doc.setFontSize(5); doc.setTextColor(90, 90, 90);
            doc.text(t('onScrew'), combX, toY(combScrewHeightMm / 10) - combScrewRadiusMm - 1, { align: 'center' });
            for (let k = 1; k <= combParams.count; k++) {
                const qk = combScrewHeightMm - combFirstOffsetMm - combPitchMm * (k - 1);
                const yk = toY(qk / 10);
                if (used.has(k)) { doc.setFillColor(99, 102, 241); doc.circle(combX, yk, 0.9, 'F'); }
                else { doc.circle(combX, yk, 0.9, 'S'); }
                doc.text(String(k), combX - 2.5, yk + 0.8, { align: 'right' });
            }
            doc.setTextColor(0, 0, 0);
        }
        const laserDist = 30;
        const laserProjM = laserDist * eyeToNock / (nockToRiser + laserDist);
        let laserProjCm = laserProjM * 100;
        if (unitSystem === 'imperial') laserProjCm = conversions.drop_to_imperial(laserProjCm);
        const laserY = toY(laserProjCm);""")
rep("    }, [results, targetDistance, eyeToNock, nockToRiser, unitSystem, language, t]);",
    "    }, [results, targetDistance, eyeToNock, nockToRiser, unitSystem, language, t, combRows, combParams, geomName, combScrewHeightMm, combFirstOffsetMm, combPitchMm, combScrewRadiusMm]);")
# la scala PDF deve includere anche vite e pettine nel range verticale
rep("""        const minP = Math.min(...projections, 0), maxP = Math.max(...projections, 0);
        const rangeMin = minP - 1, rangeMax = maxP + 1, rangeCm = rangeMax - rangeMin || 1;""",
    """        let minP = Math.min(...projections, 0), maxP = Math.max(...projections, 0);
        if (combRows && unitSystem === 'metric') {   // v9.1: la scala contiene vite e ultimo foro
            maxP = Math.max(maxP, (combScrewHeightMm + combScrewRadiusMm) / 10);
            minP = Math.min(minP, (combScrewHeightMm - combFirstOffsetMm - combPitchMm * (combParams.count - 1)) / 10);
        }
        const rangeMin = minP - 1, rangeMax = maxP + 1, rangeCm = rangeMax - rangeMin || 1;""")

# ---------------------------------------------------------------------------
# 7) Versione nel piede pagina
# ---------------------------------------------------------------------------
rep("'Arrow Ballistic Simulator v9.0 • RK4 Adaptive", "'Arrow Ballistic Simulator v9.1 • RK4 Adaptive")

# ---------------------------------------------------------------------------
# 8) Traduzioni (5 lingue). PDF: solo ASCII/WinAnsi (Helvetica di jsPDF).
# ---------------------------------------------------------------------------
TR = {
 'it': dict(sightGeometryLabel="Geometria tacca sul riser", geomExact="Esatta v9.1 (linea occhio-bersaglio)", geomLegacy="Storica v9 (linea di mira orizzontale)",
            combEnable="Pettine di fibre ottiche (fori a passo fisso)", combScrewLabel="Centro vite sopra asse freccia (mm)", combFirstLabel="Primo foro sotto la vite (mm)",
            combPitchLabel="Passo fori (mm)", combCountLabel="Numero fori", combScrewRadiusLabel="Raggio testa vite (mm)",
            holeHeader="Foro", impactHeader="Impatto (cm, + alto)", impactHeaderPdf="Imp. cm", onScrew="VITE", outOfComb="fuori"),
 'en': dict(sightGeometryLabel="Riser mark geometry", geomExact="Exact v9.1 (eye-target line)", geomLegacy="Legacy v9 (horizontal sight line)",
            combEnable="Fibre-optic comb (fixed-pitch holes)", combScrewLabel="Screw centre above arrow axis (mm)", combFirstLabel="First hole below screw (mm)",
            combPitchLabel="Hole pitch (mm)", combCountLabel="Number of holes", combScrewRadiusLabel="Screw head radius (mm)",
            holeHeader="Hole", impactHeader="Impact (cm, + high)", impactHeaderPdf="Imp. cm", onScrew="SCREW", outOfComb="out"),
 'es': dict(sightGeometryLabel="Geometria de la marca", geomExact="Exacta v9.1 (linea ojo-blanco)", geomLegacy="Historica v9 (linea de mira horizontal)",
            combEnable="Peine de fibras opticas (paso fijo)", combScrewLabel="Centro tornillo sobre eje flecha (mm)", combFirstLabel="Primer agujero bajo el tornillo (mm)",
            combPitchLabel="Paso agujeros (mm)", combCountLabel="Numero de agujeros", combScrewRadiusLabel="Radio cabeza tornillo (mm)",
            holeHeader="Agujero", impactHeader="Impacto (cm, + alto)", impactHeaderPdf="Imp. cm", onScrew="TORNILLO", outOfComb="fuera"),
 'fr': dict(sightGeometryLabel="Geometrie du repere", geomExact="Exacte v9.1 (ligne oeil-cible)", geomLegacy="Historique v9 (ligne de visee horizontale)",
            combEnable="Peigne a fibres optiques (pas fixe)", combScrewLabel="Centre vis au-dessus axe fleche (mm)", combFirstLabel="Premier trou sous la vis (mm)",
            combPitchLabel="Pas des trous (mm)", combCountLabel="Nombre de trous", combScrewRadiusLabel="Rayon tete de vis (mm)",
            holeHeader="Trou", impactHeader="Impact (cm, + haut)", impactHeaderPdf="Imp. cm", onScrew="VIS", outOfComb="hors"),
 'de': dict(sightGeometryLabel="Geometrie der Marke", geomExact="Exakt v9.1 (Linie Auge-Ziel)", geomLegacy="Alt v9 (horizontale Visierlinie)",
            combEnable="Glasfaser-Kamm (fester Lochabstand)", combScrewLabel="Schraubenmitte ueber Pfeilachse (mm)", combFirstLabel="Erstes Loch unter Schraube (mm)",
            combPitchLabel="Lochabstand (mm)", combCountLabel="Anzahl Loecher", combScrewRadiusLabel="Radius Schraubenkopf (mm)",
            holeHeader="Loch", impactHeader="Treffer (cm, + hoch)", impactHeaderPdf="Tr. cm", onScrew="SCHRAUBE", outOfComb="aus"),
}
STEP = {'it': 'stepLabel: "Passo",', 'en': 'stepLabel: "Step",', 'es': 'stepLabel: "Paso",', 'fr': 'stepLabel: "Pas",', 'de': 'stepLabel: "Schritt",'}
for lang, kv in TR.items():
    anchor = '        ' + STEP[lang] + '\n'
    add = ''.join(f'        {k}: "{v}",\n' for k, v in kv.items())
    rep(anchor, anchor + add)


# ---------------------------------------------------------------------------
# 9) PDF: "v0" in ASCII (Helvetica di jsPDF non ha il pedice: usciva "v €")
# ---------------------------------------------------------------------------
rep("doc.text(`${t('v0')}: ${v0Display.toFixed(1)}", "doc.text(`V0: ${v0Display.toFixed(1)}")

open(dst, 'w', encoding='utf-8').write(s)
print("patch v9.1 applicata:", dst)
