"""Spot-the-Ball engine app: streamlit run app.py"""
import io, json, math, os, pickle
import cv2
import numpy as np
import pandas as pd
import streamlit as st
from src.config import ROOT, MODELS, REPORTS, DATA, W, H, WIN_RADIUS
from src.model import nearest_rounds
from src.vision_features import extract, load, read_gaze, gaze_map, residual_map, body_metrics, GRID
from src import ingest_and_mine

st.set_page_config(page_title='Spot-the-Ball Engine', layout='wide')
POSE_LINKS = [(11, 12), (11, 13), (13, 15), (12, 14), (14, 16), (11, 23), (12, 24), (23, 24), (23, 25), (24, 26), (25, 27), (26, 28)]


@st.cache_resource
def engine():
    p = os.path.join(MODELS, 'engine.pkl')
    return pickle.load(open(p, 'rb')) if os.path.exists(p) else None


def manual_players(img, text):
    players = []
    for part in text.replace(';', '\n').splitlines():
        nums = [float(v) for v in part.replace(',', ' ').split()]
        if len(nums) == 2:
            p = {'head': nums, 'kp': None, 'vis': None, 'size': 300.0, 'src': 'typed'}
            p['gaze'] = read_gaze(img, p['head'])
            p.update(body_metrics(p))
            players.append(p)
    return players


def run(img, typed):
    if typed.strip():
        ps = manual_players(img, typed)
        feats = {'players': [{**p, 'kp': None} for p in ps], 'image_width': img.shape[1],
                 'ball_radius_px': round(float(np.median([p['body_px'] for p in ps])) * 0.22 / 1.8 / 2, 1) if ps else None}
        maps = {'gaze': gaze_map(ps), 'residual': residual_map(img)}
    else:
        feats, maps = extract(img)
    return feats, maps


def draw(img, feats, out, layers, k_tickets):
    vis = cv2.resize(img, (1472, 1112))
    k = 1472 / W
    P = lambda x, y: (int(x * k), int(y * k))
    if 'Probability heatmap' in layers:
        heat = cv2.resize((out['heat'] / out['heat'].max() * 255).astype(np.uint8), (1472, 1112))
        vis = cv2.addWeighted(vis, 0.7, cv2.applyColorMap(heat, cv2.COLORMAP_INFERNO), 0.3, 0)
    if 'Gaze hotspot' in layers:
        g = out['layers']['gaze']
        iy, ix = np.unravel_index(np.argmax(g), g.shape)
        cv2.drawMarker(vis, P((ix + .5) * GRID, (iy + .5) * GRID), (255, 255, 0), cv2.MARKER_TILTED_CROSS, 28, 3)
    for p in feats['players']:
        if 'Skeletons' in layers and p.get('kp'):
            for a, b in POSE_LINKS:
                cv2.line(vis, P(*p['kp'][a]), P(*p['kp'][b]), (0, 255, 0), 2)
        cv2.circle(vis, P(*p['head']), 6, (0, 255, 0), -1)
        if 'Gaze vectors' in layers and p.get('gaze'):
            dx, dy = p['gaze'][0], p['gaze'][1]
            n = math.hypot(dx, dy) or 1
            cv2.arrowedLine(vis, P(*p['head']), P(p['head'][0] + dx / n * 900, p['head'][1] + dy / n * 900), (28, 159, 255), 3, tipLength=.08)
    for i, (x, y) in enumerate(out['tickets'][k_tickets]):
        cv2.circle(vis, P(x, y), 5, (255, 255, 255), -1)
        cv2.putText(vis, str(i + 1), (P(x, y)[0] + 6, P(x, y)[1] - 6), cv2.FONT_HERSHEY_SIMPLEX, .45, (255, 255, 255), 1)
    cv2.circle(vis, P(*out['pred']), 10, (28, 159, 255), 3)
    return cv2.cvtColor(vis, cv2.COLOR_BGR2RGB)


def reasoning(feats, out, eng):
    tab, (px, py), b = out['tab'], out['pred'], out['branch_b']
    lines = []
    ps = feats['players']
    lines.append(f"**Players found:** {len(ps)}. " + '; '.join(
        f"#{i + 1} head at ({p['head'][0]:.0f}, {p['head'][1]:.0f})" + (f", face lean {p['gaze'][0]:+.2f}" if p.get('gaze') else ', face not read')
        for i, p in enumerate(ps)))
    g = out['layers']['gaze']
    iy, ix = np.unravel_index(np.argmax(g), g.shape)
    hx, hy = (ix + .5) * GRID, (iy + .5) * GRID
    lines.append(f"**Gaze:** the players' sight lines overlap most at ({hx:.0f}, {hy:.0f}), "
                 f"{tab['top_y'] - hy:.0f} px above the highest head.")
    lines.append(f"**Height rule:** past judges put the ball at {eng.ratio:.2f} × the highest head's height, "
                 f"which here is Y {eng.ratio * tab['top_y']:.0f}.")
    lines.append(f"**Offset regressor:** from the face lean ({tab['lean']:+.2f}) and body measures it puts the judges at "
                 f"({b[0]:.0f}, {b[1]:.0f}), {b[0] - tab['mid_x']:+.0f} px from the players' midpoint.")
    if feats.get('ball_radius_px'):
        lines.append(f"**Ball size:** at this scale a size-5 ball is about {2 * feats['ball_radius_px']:.0f} px across.")
    near = nearest_rounds(tab, eng.rows)
    txt = []
    for r in near:
        t = f"comp {r['comp']} (judges at {r['judge'][0]}, {r['judge'][1]})"
        if r.get('rule'):
            t += f": the judges' main rule was *{r['rule'].replace('_', ' ')}*"
        txt.append(t)
    lines.append('**Most similar past rounds:** ' + '; '.join(txt) + '.')
    lines.append(f"**Final pick ({px:.0f}, {py:.0f})** blends the heatmap (past spots, gaze, height band) with the regressor.")
    return lines


def backtest_table():
    p = os.path.join(REPORTS, 'backtest_results.csv')
    return pd.read_csv(p) if os.path.exists(p) else None


eng = engine()
t1, t2, t3 = st.tabs(['Predict current competition', 'Historical backtest scorecard', 'Dataset & transcript explorer'])

with t1:
    if eng is None:
        st.error('No trained engine yet. Run: python -m src.train')
    up = st.file_uploader('Competition image (any resolution, uncropped)', type=['jpg', 'jpeg', 'png', 'webp'])
    c1, c2 = st.columns([1, 1])
    k_tickets = c1.selectbox('Tickets to spread', [1, 5, 10, 16], index=2)
    typed = c2.text_input('Optional: player head positions on the 4416 × 3336 grid, e.g. "2120 2100; 2790 2100"',
                          help='Use this if the green head dots miss a player.')
    layers = st.multiselect('Layers', ['Probability heatmap', 'Skeletons', 'Gaze vectors', 'Gaze hotspot'],
                            default=['Probability heatmap', 'Gaze vectors', 'Gaze hotspot'])
    if up is not None and eng is not None:
        img = load(up.getvalue())
        with st.spinner('Reading players, faces and gaze…'):
            feats, maps = run(img, typed)
            out = eng.predict(feats, maps)
        if not feats['players']:
            st.warning('No players found. Type their head positions above.')
        px, py = out['pred']
        st.metric('AI predicted centre (X, Y)', f'{px:.0f}, {py:.0f}')
        bt = backtest_table()
        if bt is not None:
            st.caption(f"Leave-one-out on {len(bt)} past rounds: median miss {bt['err_judge_px'].median():.0f} px; "
                       f"best of {k_tickets} tickets median {bt[f'best_of_{k_tickets}_tickets_px'].median():.0f} px; "
                       f"winners were within {WIN_RADIUS} px.")
        left, right = st.columns([3, 2])
        left.image(draw(img, feats, out, layers, k_tickets), use_container_width=True)
        tickets = pd.DataFrame([{'ticket': i + 1, 'x': round(x), 'y': round(y)} for i, (x, y) in enumerate(out['tickets'][k_tickets])])
        right.subheader('Ticket coordinates')
        right.dataframe(tickets, hide_index=True, use_container_width=True)
        right.download_button('Download CSV', tickets.to_csv(index=False), 'tickets.csv', 'text/csv')
        right.subheader('Reasoning')
        for line in reasoning(feats, out, eng):
            right.markdown('- ' + line)

with t2:
    bt = backtest_table()
    if bt is None:
        st.info('Run python -m src.backtest first.')
    else:
        a, b, c, d = st.columns(4)
        a.metric('Median miss (AI pick)', f"{bt['err_judge_px'].median():.0f} px")
        b.metric('Closest round', f"{bt['err_judge_px'].min():.0f} px")
        c.metric('Plain baseline median', f"{bt['baseline_err_px'].median():.0f} px")
        d.metric('Best of 16 tickets median', f"{bt['best_of_16_tickets_px'].median():.0f} px")
        st.dataframe(bt, hide_index=True, use_container_width=True)
        comp = st.selectbox('Show round', bt['comp'].tolist())
        p = os.path.join(REPORTS, 'backtest_plots', f'comp_{comp}_comparison.png')
        if os.path.exists(p):
            st.image(p, caption="Red: judges' pick · Blue: winner's pick · Orange: AI pick · White: 16-ticket spread · Green: players found")

with t3:
    p = os.path.join(DATA, 'master_dataset.json')
    if not os.path.exists(p):
        st.info('Run python -m src.ingest_and_mine build first.')
    else:
        m = json.load(open(p))
        df = pd.DataFrame(m['comps'])
        cols = ['comp', 'judge_x', 'judge_y', 'winner_x', 'winner_y', 'transcript', 'primary_action_type', 'dominant_cue',
                'spatial_offset_rule', 'panel_spread_x', 'panel_spread_y']
        st.dataframe(df[[c for c in cols if c in df]], hide_index=True, use_container_width=True)
        st.subheader('Judges (letters, not names): their most-used cues')
        st.dataframe(pd.DataFrame([{'judge': j, **v} for j, v in m['judge_panel_notes'].items()]), hide_index=True)
        comp = st.selectbox('Inspect round', df['comp'].tolist(), key='inspect')
        row = next(r for r in m['comps'] if r['comp'] == comp)
        l, r = st.columns([3, 2])
        if row.get('image') and os.path.exists(os.path.join(ROOT, row['image'])):
            l.image(cv2.cvtColor(cv2.resize(cv2.imread(os.path.join(ROOT, row['image'])), (1104, 834)), cv2.COLOR_BGR2RGB))
        r.json({k: v for k, v in row.items() if k in ('primary_action_type', 'dominant_cue', 'spatial_offset_rule', 'judge_cues', 'judge_picks')})
        with r.form('edit'):
            jx = st.number_input("Judges' X", value=int(row['judge_x'])); jy = st.number_input("Judges' Y", value=int(row['judge_y']))
            wx = st.number_input("Winner's X", value=int(row['winner_x'] or 0)); wy = st.number_input("Winner's Y", value=int(row['winner_y'] or 0))
            if st.form_submit_button('Save correction'):
                op = os.path.join(DATA, 'overrides.json')
                over = json.load(open(op)) if os.path.exists(op) else {}
                over[str(comp)] = {'judge_x': int(jx), 'judge_y': int(jy), 'winner_x': int(wx), 'winner_y': int(wy)}
                json.dump(over, open(op, 'w'), indent=1)
                ingest_and_mine.build()
                st.success('Saved. Re-run python -m src.train and python -m src.backtest to use it.')
