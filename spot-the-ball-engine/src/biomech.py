"""Upper-body mechanics per player and the play archetype.

Pose keypoints (MediaPipe numbering): 0 nose, 11/12 shoulders, 15/16 wrists, 23/24 hips, 25/26 knees, 27/28 ankles.
"""
import math
import numpy as np


def upper_body(p):
    """Neck base, shoulder width, torso angle, neck extension and head elevation; None where unseen."""
    k, hp = p.get('kp'), p.get('pose3d')
    out = {'neck': None, 'shoulder_w_px': None, 'torso_deg': None, 'neck_ext_deg': None, 'head_elev': None,
           'knee_up': None}
    if hp:
        # Head pitch from the face mesh: negative is chin up. Recoil (head thrown back) reads as strongly negative.
        out['neck_ext_deg'] = -hp['pitch']
    if not k:
        return out
    sh = ((k[11][0] + k[12][0]) / 2, (k[11][1] + k[12][1]) / 2)
    hip = ((k[23][0] + k[24][0]) / 2, (k[23][1] + k[24][1]) / 2)
    out['neck'] = [round(sh[0], 1), round(sh[1], 1)]
    out['shoulder_w_px'] = round(math.dist(k[11], k[12]), 1)
    out['torso_deg'] = round(math.degrees(math.atan2(sh[0] - hip[0], hip[1] - sh[1])), 1)
    unit = (hp or {}).get('head_h_px') or math.dist(sh, hip) / 2.6 or 1
    out['head_elev'] = round((sh[1] - p['head'][1]) / unit, 2)
    # A knee at hip height or above: a volley or a high kick rather than a header.
    out['knee_up'] = bool(min(k[25][1], k[26][1]) < hip[1] + 0.15 * math.dist(sh, hip))
    return out


def gaze_angle(g):
    """Screen angle of a gaze vector, 0 = straight up, positive = to the right."""
    return math.degrees(math.atan2(g[0], -g[1])) if g else None


def archetype(players):
    """One of contested_aerial_header, aerial_duel, uncontested_header, volley_strike, goalkeeper_save,
    with the measurements that decided it."""
    ps = sorted(players, key=lambda q: q['head'][1])
    m = {}
    if any((q.get('mech') or {}).get('knee_up') for q in ps):
        name = 'volley_strike'
    elif any((q.get('arm_raise') or 0) > 1.2 and abs(q.get('lean_deg') or 0) > 25 for q in ps):
        # Both wrists far above the shoulders with the body laid out sideways: a diving save.
        name = 'goalkeeper_save'
    elif len(ps) >= 2 and abs(ps[0]['head'][0] - ps[1]['head'][0]) < 1200:
        a0, a1 = gaze_angle(ps[0].get('gaze2d') or ps[0].get('gaze')), gaze_angle(ps[1].get('gaze2d') or ps[1].get('gaze'))
        unit = np.median([q['pose3d']['head_h_px'] for q in ps[:2] if q.get('pose3d')] or [250])
        m['head_height_gap_heads'] = round((ps[1]['head'][1] - ps[0]['head'][1]) / unit, 2)
        m['torso_tilt_deg'] = [(q.get('mech') or {}).get('torso_deg') for q in ps[:2]]
        if a0 is not None and a1 is not None:
            # Gaze lines converge when the left player looks further right than the right player does.
            left, right = sorted(ps[:2], key=lambda q: q['head'][0])
            al, ar = gaze_angle(left.get('gaze2d') or left.get('gaze')), gaze_angle(right.get('gaze2d') or right.get('gaze'))
            m['gaze_convergence_deg'] = round(al - ar, 1)
            name = 'contested_aerial_header' if al - ar > -10 else 'aerial_duel'
        else:
            name = 'contested_aerial_header'
    elif ps:
        name = 'uncontested_header'
    else:
        name = 'unknown'
    labels = {'contested_aerial_header': 'Contested aerial header', 'aerial_duel': 'Aerial duel (looks not converging)',
              'uncontested_header': 'Uncontested header', 'volley_strike': 'Volley / strike',
              'goalkeeper_save': 'Goalkeeper save', 'unknown': 'No players found'}
    return {'name': name, 'label': labels[name], 'metrics': m}


def dominance(players):
    """Scores for who attacks the ball: higher head, head thrown further back, torso leaning in.
    Returns the players sorted strongest first with a 0..1 share each."""
    ps = [q for q in players]
    if len(ps) < 2:
        return [(q, 1.0) for q in ps]
    unit = np.median([q['pose3d']['head_h_px'] for q in ps if q.get('pose3d')] or [250])
    cx = np.mean([q['head'][0] for q in ps])
    s = []
    for q in ps:
        me = q.get('mech') or {}
        elev = -(q['head'][1] - min(o['head'][1] for o in ps)) / unit
        recoil = (me.get('neck_ext_deg') or 0) / 30
        t = me.get('torso_deg') or 0
        lean_in = (t if q['head'][0] < cx else -t) / 20
        s.append(elev + 0.5 * recoil + 0.5 * lean_in)
    e = np.exp(np.array(s) - max(s))
    w = e / e.sum()
    return sorted(zip(ps, w.tolist()), key=lambda z: -z[1])
