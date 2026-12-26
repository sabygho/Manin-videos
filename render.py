import glob
import os
import shutil
import subprocess
import sys
import time

# ==========================================================
# CONFIGURATION (চাইলে এখান থেকে মডিউল বা কোয়ালিটি বদলাতে পারবে)
# ==========================================================
# সব ৬টা একসাথে রেন্ডার করতে [1, 2, 3, 4, 5, 6] রাখো।
# শুধু নির্দিষ্ট কোনো টপিক চাইলে যেমন [1, 3] লিখে দিতে পারো।
MODULES_TO_RENDER = [1, 2, 3, 4, 5, 6]

# কোয়ালিটি: "-ql" (480p দ্রুত), "-qm" (720p HD - সেরা ব্যালেন্স), "-qh" (1080p Full HD)
QUALITY = "-qm"

SCENE_MAP = {
    1: ("Module01_RotationOfAxes", "01_Rotation_of_Axes.mp4"),
    2: ("Module02_LocusDeepDive", "02_Locus_Deep_Dive.mp4"),
    3: ("Module03_ParametricAuxiliaryCircle", "03_Parametric_and_Auxiliary_Circle.mp4"),
    4: ("Module04_HyperbolaAsymptotes", "04_Hyperbola_Asymptotes.mp4"),
    5: ("Module05_DirectorCircle", "05_Director_Circle.mp4"),
    6: ("Module06_OpticalReflection", "06_Optical_Reflection_Property.mp4"),
}

MANIM_SCRIPT = r'''
import hashlib
import os
import subprocess
import time
import numpy as np
from manim import *

config.background_color = "#0E1117"

VOICE = "en-US-AndrewNeural"
TTS_DIR = "_tts_cache"
os.makedirs(TTS_DIR, exist_ok=True)


def get_audio_duration(filepath):
    try:
        out = subprocess.check_output(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                filepath,
            ],
            stderr=subprocess.STDOUT,
        ).decode("utf-8").strip()
        return max(0.6, float(out))
    except Exception:
        return 3.0


def synthesize_voice(text):
    h = hashlib.md5((VOICE + "|" + text).encode("utf-8")).hexdigest()[:14]
    mp3_path = os.path.join(TTS_DIR, f"{h}.mp3")
    wav_path = os.path.join(TTS_DIR, f"{h}.wav")

    if os.path.exists(wav_path) and os.path.getsize(wav_path) > 1000:
        return wav_path, get_audio_duration(wav_path)

    for attempt in range(3):
        try:
            subprocess.run(
                ["edge-tts", "--voice", VOICE, "--text", text, "--write-media", mp3_path],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=45,
            )
            subprocess.run(
                ["ffmpeg", "-y", "-i", mp3_path, "-ar", "24000", "-ac", "1", wav_path],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
            )
            if os.path.exists(wav_path) and os.path.getsize(wav_path) > 1000:
                return wav_path, get_audio_duration(wav_path)
        except Exception:
            time.sleep(1.5 * (attempt + 1))

    est_dur = max(2.2, len(text.split()) / 2.3)
    return None, est_dur


def make_right_angle(vertex, p1, p2, size=0.22, color=YELLOW):
    v1 = p1 - vertex
    v2 = p2 - vertex
    n1, n2 = np.linalg.norm(v1), np.linalg.norm(v2)
    if n1 < 1e-5 or n2 < 1e-5:
        return VMobject()
    u1 = (v1 / n1) * size
    u2 = (v2 / n2) * size
    elbow = VMobject(color=color, stroke_width=2.5)
    elbow.set_points_as_corners([vertex + u1, vertex + u1 + u2, vertex + u2])
    return elbow


def safe_line(p1, p2, **kwargs):
    if np.linalg.norm(p2 - p1) < 1e-4:
        return VMobject()
    return Line(p1, p2, **kwargs)


def safe_dashed_line(p1, p2, **kwargs):
    if np.linalg.norm(p2 - p1) < 1e-4:
        return VMobject()
    return DashedLine(p1, p2, **kwargs)


class DeepDiveScene(Scene):
    def setup_stage(self, module_num, title_text, subtitle_text=""):
        self.right_items = VGroup()
        header = Text(f"Module {module_num}: {title_text}", font_size=30, color=BLUE_B, weight=BOLD)
        header.to_edge(UP, buff=0.22)
        if header.width > 13.4:
            header.scale_to_fit_width(13.4)

        top_line = Line(LEFT * 6.8, RIGHT * 6.8, color=GREY_D, stroke_width=1.5)
        top_line.next_to(header, DOWN, buff=0.14)

        divider = Line(
            top_line.get_center() + RIGHT * 0.15,
            DOWN * 3.75 + RIGHT * 0.15,
            color=GREY_D,
            stroke_width=1.3,
        )

        self.stage_center = LEFT * 3.45 + DOWN * 0.35
        self.right_x_left = 0.48
        self.right_max_w = 6.35
        self.right_top_y = top_line.get_y() - 0.35

        self.play(Write(header), Create(top_line), Create(divider), run_time=1.0)
        if subtitle_text:
            sub = Text(subtitle_text, font_size=20, color=GREY_B)
            sub.next_to(header, DOWN, buff=0.22)
            self.play(FadeIn(sub, shift=UP * 0.15), run_time=0.6)
            self.wait(0.6)
            self.play(FadeOut(sub), run_time=0.4)
        return header, top_line, divider

    def fit_right(self, mob, max_w=None):
        mw = max_w or self.right_max_w
        if mob.width > mw:
            mob.scale_to_fit_width(mw)
        return mob

    def place_right_stack(self, items, buff=0.26, top_y=None):
        ty = top_y if top_y is not None else self.right_top_y
        grp = VGroup(*items)
        for m in grp:
            self.fit_right(m)
        grp.arrange(DOWN, aligned_edge=LEFT, buff=buff)
        grp.move_to(np.array([self.right_x_left + grp.width / 2, ty - grp.height / 2, 0.0]))
        if grp.get_bottom()[1] < -3.7:
            avail = ty - (-3.65)
            grp.scale_to_fit_height(avail)
            grp.move_to(np.array([self.right_x_left + grp.width / 2, ty - grp.height / 2, 0.0]))
        return grp

    def speak(self, text, anims=None, anim_time=None, pad=0.35):
        wav_path, dur = synthesize_voice(text)
        if wav_path and os.path.exists(wav_path):
            self.add_sound(wav_path)
        if anims:
            if not isinstance(anims, (list, tuple)):
                anims = [anims]
            rt = anim_time if anim_time is not None else min(dur, max(1.0, dur * 0.78))
            rt = max(0.3, rt)
            self.play(*anims, run_time=rt)
            rem = max(0.0, dur - rt) + pad
            if rem > 0.05:
                self.wait(rem)
        else:
            self.wait(dur + pad)


# ==============================================================================
# MODULE 1: ROTATION OF AXES & ELIMINATING THE XY-TERM
# ==============================================================================
class Module01_RotationOfAxes(DeepDiveScene):
    def construct(self):
        self.setup_stage(1, "Rotation of Axes & Eliminating the xy-Term")

        axes = Axes(
            x_range=[-3.5, 3.5, 1],
            y_range=[-3.5, 3.5, 1],
            x_length=5.8,
            y_length=5.8,
            axis_config={"color": GREY_B, "stroke_width": 2, "include_tip": True},
        ).move_to(self.stage_center)
        x_lbl = MathTex("x", color=GREY_B, font_size=28).next_to(axes.x_axis.get_end(), RIGHT, buff=0.1)
        y_lbl = MathTex("y", color=GREY_B, font_size=28).next_to(axes.y_axis.get_end(), UP, buff=0.1)

        P_coord = np.array([2.2, 1.5])
        r_val = np.linalg.norm(P_coord)
        alpha_val = np.arctan2(P_coord[1], P_coord[0])
        P_pt = axes.c2p(P_coord[0], P_coord[1])
        O_pt = axes.c2p(0, 0)

        p_dot = Dot(P_pt, color=YELLOW, radius=0.08)
        p_lbl = MathTex("P(x, y)", color=YELLOW, font_size=26).next_to(p_dot, UR, buff=0.1)
        r_vec = Line(O_pt, P_pt, color=YELLOW, stroke_width=2.5)

        theta_t = ValueTracker(0.0)

        def get_rot_axis(angle_offset, col):
            ang = theta_t.get_value() + angle_offset
            u = np.array([np.cos(ang), np.sin(ang)])
            p_neg = axes.c2p(*(-3.1 * u))
            p_pos = axes.c2p(*(3.1 * u))
            return Arrow(p_neg, p_pos, buff=0, color=col, stroke_width=2.5, tip_length=0.18)

        rot_X = always_redraw(lambda: get_rot_axis(0.0, TEAL_C))
        rot_Y = always_redraw(lambda: get_rot_axis(PI / 2, TEAL_C))
        X_lbl = always_redraw(
            lambda: MathTex("X", color=TEAL_C, font_size=28).move_to(
                axes.c2p(*(3.35 * np.cos(theta_t.get_value()), 3.35 * np.sin(theta_t.get_value())))
            )
        )
        Y_lbl = always_redraw(
            lambda: MathTex("Y", color=TEAL_C, font_size=28).move_to(
                axes.c2p(*(-3.35 * np.sin(theta_t.get_value()), 3.35 * np.cos(theta_t.get_value())))
            )
        )

        proj_X = always_redraw(
            lambda: safe_dashed_line(
                P_pt,
                axes.c2p(*(
                    (P_coord[0] * np.cos(theta_t.get_value()) + P_coord[1] * np.sin(theta_t.get_value()))
                    * np.array([np.cos(theta_t.get_value()), np.sin(theta_t.get_value())])
                )),
                color=TEAL_B,
                stroke_width=1.8,
            )
        )
        angle_arc = always_redraw(
            lambda: Arc(
                radius=0.85,
                start_angle=0,
                angle=max(0.01, theta_t.get_value()),
                arc_center=O_pt,
                color=ORANGE,
                stroke_width=3,
            ) if theta_t.get_value() > 0.03 else VMobject()
        )

        self.speak(
            "When we rotate our coordinate axes counterclockwise by an angle theta, the point P itself never moves. Only its description changes.",
            anims=[Create(axes), Write(x_lbl), Write(y_lbl), FadeIn(p_dot), Write(p_lbl), Create(r_vec)],
        )

        self.add(rot_X, rot_Y, X_lbl, Y_lbl, proj_X, angle_arc)
        self.speak(
            "Let us rotate the new X and Y axes smoothly by theta. Notice how the projections of P onto the teal axes shrink and shift cleanly.",
            anims=[theta_t.animate.set_value(35 * DEGREES)],
            anim_time=2.8,
        )

        # Part 1 Derivation: Polar -> Transformation Formulas
        s1_t = Text("1. Coordinate Transformation", font_size=23, color=ORANGE, weight=BOLD)
        s1_1 = MathTex(r"x = r\cos\alpha, \quad y = r\sin\alpha", font_size=28)
        s1_2 = MathTex(r"X = r\cos(\alpha - \theta), \quad Y = r\sin(\alpha - \theta)", font_size=27, color=TEAL_B)
        s1_3 = MathTex(r"\text{Expanding }\cos(\alpha-\theta)\text{ and }\sin(\alpha-\theta):", font_size=24, color=GREY_B)
        s1_4 = MathTex(r"x = X\cos\theta - Y\sin\theta", font_size=30, color=YELLOW)
        s1_5 = MathTex(r"y = X\sin\theta + Y\cos\theta", font_size=30, color=YELLOW)
        s1_box = SurroundingRectangle(VGroup(s1_4, s1_5), color=YELLOW, buff=0.14)
        s1_grp = self.place_right_stack([s1_t, s1_1, s1_2, s1_3, s1_4, s1_5], buff=0.26)
        s1_box = SurroundingRectangle(VGroup(s1_4, s1_5), color=YELLOW, buff=0.14)

        self.speak(
            "In polar coordinates, P lies at distance r and angle alpha from the original x-axis. Relative to the rotated X-axis, its angle is simply alpha minus theta.",
            anims=[Write(s1_t), Write(s1_1), Write(s1_2)],
        )
        self.speak(
            "Expanding the compound angle identities gives the famous rotation equations: x equals X cosine theta minus Y sine theta, and y equals X sine theta plus Y cosine theta.",
            anims=[FadeIn(s1_3), Write(s1_4), Write(s1_5), Create(s1_box)],
        )

        # Part 2: Eliminating the xy-term on a live tilted ellipse
        self.play(FadeOut(s1_grp), FadeOut(s1_box), FadeOut(p_dot), FadeOut(p_lbl), FadeOut(r_vec), FadeOut(proj_X))

        # 5x^2 - 6xy + 5y^2 = 8 -> rotated 45 deg -> X^2/4 + Y^2/1 = 1
        tilted_ellipse = ParametricFunction(
            lambda t: axes.c2p(
                (2.0 * np.cos(t) - 1.0 * np.sin(t)) / np.sqrt(2),
                (2.0 * np.cos(t) + 1.0 * np.sin(t)) / np.sqrt(2),
            ),
            t_range=[0, TAU, 0.04],
            color=RED_C,
            stroke_width=3.5,
        )

        s2_t = Text("2. Eliminating the xy-Term", font_size=23, color=ORANGE, weight=BOLD)
        s2_1 = MathTex(r"ax^2 + 2hxy + by^2 = c", font_size=28)
        s2_2 = MathTex(r"\text{New cross-term: } 2H = 2h\cos 2\theta - (a-b)\sin 2\theta", font_size=25, color=BLUE_B)
        s2_3 = MathTex(r"\text{Set } H = 0 \implies \tan 2\theta = \frac{2h}{a - b}", font_size=30, color=YELLOW)
        s2_4 = MathTex(r"\text{Example: } 5x^2 - 6xy + 5y^2 = 8", font_size=26, color=RED_C)
        s2_5 = MathTex(r"a = b = 5 \implies \theta = 45^\circ", font_size=27, color=TEAL_C)
        s2_6 = MathTex(r"\frac{X^2}{4} + \frac{Y^2}{1} = 1", font_size=32, color=GREEN_C)
        s2_7 = MathTex(r"\text{Invariants: } a+b = A+B,\;\; ab - h^2 = AB - H^2", font_size=23, color=GREY_B)
        s2_grp = self.place_right_stack([s2_t, s2_1, s2_2, s2_3, s2_4, s2_5, s2_6, s2_7], buff=0.22)

        self.speak(
            "Now for the real power of rotation. Consider a general tilted conic with a messy xy cross-term, like 5 x squared minus 6 x y plus 5 y squared equals 8.",
            anims=[theta_t.animate.set_value(0.0), Create(tilted_ellipse), Write(s2_t), Write(s2_1), Write(s2_4)],
            anim_time=2.5,
        )
        self.speak(
            "Substituting our rotation equations gives a new cross-term coefficient 2 H. Setting H to zero yields the golden formula: tangent of 2 theta equals 2 h divided by a minus b.",
            anims=[Write(s2_2), Write(s2_3)],
        )
        self.speak(
            "Here a equals b equals 5, so 2 theta is 90 degrees, meaning theta is 45 degrees. Watch what happens as we lock the teal axes onto 45 degrees!",
            anims=[Write(s2_5), theta_t.animate.set_value(45 * DEGREES)],
            anim_time=2.8,
        )
        self.speak(
            "The axes align perfectly with the ellipse's symmetry! The cross-term vanishes completely, revealing standard form X squared over 4 plus Y squared over 1 equals 1, while the trace a plus b and determinant a b minus h squared remain invariant.",
            anims=[tilted_ellipse.animate.set_color(GREEN_C), Write(s2_6), Write(s2_7)],
        )
        self.wait(0.8)


# ==============================================================================
# MODULE 2: LOCUS — GEOMETRY MEETS ALGEBRA
# ==============================================================================
class Module02_LocusDeepDive(DeepDiveScene):
    def construct(self):
        self.setup_stage(2, "Locus: Translating Geometry into Algebra")

        # Part 1: Sliding Ladder (Midpoint & Trammel of Archimedes)
        axes = Axes(
            x_range=[-0.8, 5.2, 1],
            y_range=[-0.8, 5.2, 1],
            x_length=5.6,
            y_length=5.6,
            axis_config={"color": GREY_B, "stroke_width": 2, "include_tip": True},
        ).move_to(self.stage_center)
        xl = MathTex("x", color=GREY_B, font_size=26).next_to(axes.x_axis.get_end(), RIGHT, buff=0.08)
        yl = MathTex("y", color=GREY_B, font_size=26).next_to(axes.y_axis.get_end(), UP, buff=0.08)

        alg_t = Text("The 4-Step Locus Algorithm", font_size=23, color=ORANGE, weight=BOLD)
        alg_1 = Text("1. Let moving point be P(h, k).", font_size=20)
        alg_2 = Text("2. Express geometric law with parameters.", font_size=20)
        alg_3 = Text("3. Eliminate all temporary parameters.", font_size=20)
        alg_4 = Text("4. Replace (h, k) with (x, y).", font_size=20, color=YELLOW)
        alg_grp = self.place_right_stack([alg_t, alg_1, alg_2, alg_3, alg_4], buff=0.26)

        self.speak(
            "A locus is the exact path traced by a moving point obeying a geometric rule. Every locus problem follows one universal four-step algorithm: assume point h, k, write the law, eliminate temporary parameters, and replace h, k with x, y.",
            anims=[Create(axes), Write(xl), Write(yl), Write(alg_grp)],
            anim_time=3.5,
        )

        self.play(FadeOut(alg_grp), run_time=0.5)

        # Sliding Rod of length L = 4.5
        L = 4.5
        th = ValueTracker(82 * DEGREES)

        A_dot = always_redraw(lambda: Dot(axes.c2p(L * np.cos(th.get_value()), 0), color=BLUE_C, radius=0.07))
        B_dot = always_redraw(lambda: Dot(axes.c2p(0, L * np.sin(th.get_value())), color=BLUE_C, radius=0.07))
        rod = always_redraw(lambda: Line(A_dot.get_center(), B_dot.get_center(), color=WHITE, stroke_width=4))

        # Midpoint M (ratio 1:1) and general point P (a=1.35 from B, b=3.15 from A -> h = 3.15 cos, k = 1.35 sin)
        M_dot = always_redraw(
            lambda: Dot(axes.c2p(0.5 * L * np.cos(th.get_value()), 0.5 * L * np.sin(th.get_value())), color=YELLOW, radius=0.08)
        )
        P_dot = always_redraw(
            lambda: Dot(axes.c2p(3.2 * np.cos(th.get_value()), 1.3 * np.sin(th.get_value())), color=GREEN_C, radius=0.08)
        )
        M_trace = TracedPath(M_dot.get_center, stroke_color=YELLOW, stroke_width=3.2)
        P_trace = TracedPath(P_dot.get_center, stroke_color=GREEN_C, stroke_width=3.2)

        d1_t = Text("Demo 1: The Sliding Ladder", font_size=23, color=ORANGE, weight=BOLD)
        d1_1 = MathTex(r"A = (L\cos\theta, 0),\quad B = (0, L\sin\theta)", font_size=25, color=BLUE_B)
        d1_2 = MathTex(r"\text{Midpoint } M(h,k) = \left(\frac{L}{2}\cos\theta,\, \frac{L}{2}\sin\theta\right)", font_size=24, color=YELLOW)
        d1_3 = MathTex(r"\text{Eliminate }\theta:\;\; x^2 + y^2 = \left(\frac{L}{2}\right)^2", font_size=27, color=YELLOW)
        d1_4 = MathTex(r"\text{General point } (h = b\cos\theta,\; k = a\sin\theta):", font_size=23, color=GREEN_C)
        d1_5 = MathTex(r"\frac{x^2}{b^2} + \frac{y^2}{a^2} = 1 \quad (\text{Ellipse!})", font_size=28, color=GREEN_C)
        d1_grp = self.place_right_stack([d1_t, d1_1, d1_2, d1_3, d1_4, d1_5], buff=0.25)

        self.add(M_trace, P_trace, rod, A_dot, B_dot, M_dot, P_dot)
        self.speak(
            "Consider a ladder of fixed length L sliding between the wall and the floor. Its angle theta is our temporary parameter.",
            anims=[Write(d1_t), Write(d1_1), Write(d1_2)],
        )
        self.speak(
            "Watch the yellow midpoint M and the green off-center point P as the ladder slides down. Squaring and adding eliminates theta using cosine squared plus sine squared equals 1!",
            anims=[th.animate.set_value(8 * DEGREES), Write(d1_3)],
            anim_time=3.5,
        )
        self.speak(
            "The midpoint traces a perfect circular arc of radius L over 2, while any off-center point traces an ellipse! This classic mechanism is called the Trammel of Archimedes.",
            anims=[Write(d1_4), Write(d1_5), th.animate.set_value(82 * DEGREES)],
            anim_time=3.0,
        )

        # Part 2: Apollonius Circle (Constant Distance Ratio PA/PB = 2)
        self.play(
            FadeOut(VGroup(axes, xl, yl, rod, A_dot, B_dot, M_dot, P_dot, M_trace, P_trace, d1_grp)),
            run_time=0.7,
        )

        axes2 = Axes(
            x_range=[-2.5, 5.2, 1],
            y_range=[-3.2, 3.2, 1],
            x_length=5.8,
            y_length=5.0,
            axis_config={"color": GREY_B, "stroke_width": 2, "include_tip": True},
        ).move_to(self.stage_center)

        # A(-1.5, 0), B(1.5, 0), PA/PB = 2 -> Circle center (2.5, 0), radius 2.0
        ptA = axes2.c2p(-1.5, 0)
        ptB = axes2.c2p(1.5, 0)
        dotA = Dot(ptA, color=RED_C, radius=0.08)
        dotB = Dot(ptB, color=BLUE_C, radius=0.08)
        lblA = MathTex("A(-1.5,0)", font_size=21, color=RED_C).next_to(dotA, DOWN, buff=0.14)
        lblB = MathTex("B(1.5,0)", font_size=21, color=BLUE_C).next_to(dotB, DOWN, buff=0.14)

        phi = ValueTracker(0.0)
        dotP2 = always_redraw(
            lambda: Dot(axes2.c2p(2.5 + 2.0 * np.cos(phi.get_value()), 2.0 * np.sin(phi.get_value())), color=YELLOW, radius=0.08)
        )
        segPA = always_redraw(lambda: Line(ptA, dotP2.get_center(), color=RED_B, stroke_width=2.2))
        segPB = always_redraw(lambda: Line(ptB, dotP2.get_center(), color=BLUE_B, stroke_width=2.2))
        trace2 = TracedPath(dotP2.get_center, stroke_color=TEAL_C, stroke_width=3.5)

        d2_t = Text("Demo 2: Apollonius Circle", font_size=23, color=ORANGE, weight=BOLD)
        d2_1 = MathTex(r"\text{Condition: } \frac{PA}{PB} = \lambda \quad (\lambda = 2)", font_size=27, color=YELLOW)
        d2_2 = MathTex(r"(h + 1.5)^2 + k^2 = 4\big((h - 1.5)^2 + k^2\big)", font_size=24)
        d2_3 = MathTex(r"3h^2 + 3k^2 - 15h + 6.75 = 0", font_size=25, color=BLUE_B)
        d2_4 = MathTex(r"(x - 2.5)^2 + y^2 = 2^2", font_size=29, color=TEAL_C)
        d2_5 = MathTex(r"\lambda = 1 \to \text{Perpendicular Bisector}", font_size=23, color=GREY_B)
        d2_6 = MathTex(r"\lambda \neq 1 \to \text{Circle (Apollonius)}", font_size=23, color=TEAL_B)
        d2_grp = self.place_right_stack([d2_t, d2_1, d2_2, d2_3, d2_4, d2_5, d2_6], buff=0.22)

        self.play(Create(axes2), FadeIn(dotA, dotB), Write(lblA), Write(lblB), run_time=0.9)
        self.add(trace2, segPA, segPB, dotP2)
        self.speak(
            "Now suppose a point P moves so that its distance from A is always twice its distance from B. What curve does it trace? Surprisingly, it is not an ellipse—it is a circle!",
            anims=[Write(d2_t), Write(d2_1), Write(d2_2)],
        )
        self.speak(
            "Squaring both sides and completing the square reveals a circle centered at 2.5 comma 0 with radius 2. Whenever lambda equals 1, you get the perpendicular bisector; for any other positive ratio, you get an Apollonius circle.",
            anims=[phi.animate.set_value(TAU), Write(d2_3), Write(d2_4), Write(d2_5), Write(d2_6)],
            anim_time=4.2,
        )
        self.wait(0.8)


# ==============================================================================
# MODULE 3: PARAMETRIC FORM & THE AUXILIARY CIRCLE
# ==============================================================================
class Module03_ParametricAuxiliaryCircle(DeepDiveScene):
    def construct(self):
        self.setup_stage(3, "Parametric Form & The Auxiliary Circle")

        a, b = 2.8, 1.65
        axes = Axes(
            x_range=[-3.5, 3.5, 1],
            y_range=[-3.5, 3.5, 1],
            x_length=5.8,
            y_length=5.8,
            axis_config={"color": GREY_B, "stroke_width": 2, "include_tip": True},
        ).move_to(self.stage_center)

        ellipse = ParametricFunction(
            lambda t: axes.c2p(a * np.cos(t), b * np.sin(t)),
            t_range=[0, TAU, 0.04],
            color=YELLOW,
            stroke_width=3.5,
        )
        aux_circle = ParametricFunction(
            lambda t: axes.c2p(a * np.cos(t), a * np.sin(t)),
            t_range=[0, TAU, 0.04],
            color=BLUE_C,
            stroke_width=2.5,
        )
        min_circle = ParametricFunction(
            lambda t: axes.c2p(b * np.cos(t), b * np.sin(t)),
            t_range=[0, TAU, 0.04],
            color=PURPLE_B,
            stroke_width=1.8,
        )

        th = ValueTracker(52 * DEGREES)
        O_pt = axes.c2p(0, 0)

        Q_dot = always_redraw(lambda: Dot(axes.c2p(a * np.cos(th.get_value()), a * np.sin(th.get_value())), color=BLUE_B, radius=0.08))
        R_dot = always_redraw(lambda: Dot(axes.c2p(b * np.cos(th.get_value()), b * np.sin(th.get_value())), color=PURPLE_B, radius=0.07))
        P_dot = always_redraw(lambda: Dot(axes.c2p(a * np.cos(th.get_value()), b * np.sin(th.get_value())), color=YELLOW, radius=0.09))
        N_dot = always_redraw(lambda: Dot(axes.c2p(a * np.cos(th.get_value()), 0), color=WHITE, radius=0.05))

        ray_OQ = always_redraw(lambda: Line(O_pt, Q_dot.get_center(), color=BLUE_C, stroke_width=2.5))
        ray_OP = always_redraw(lambda: Line(O_pt, P_dot.get_center(), color=RED_C, stroke_width=2.2))
        vert_QN = always_redraw(lambda: safe_dashed_line(Q_dot.get_center(), N_dot.get_center(), color=TEAL_B, stroke_width=2.0))
        horiz_RP = always_redraw(lambda: safe_dashed_line(R_dot.get_center(), P_dot.get_center(), color=PURPLE_A, stroke_width=1.8))

        arc_theta = always_redraw(
            lambda: Arc(
                radius=0.85,
                start_angle=0,
                angle=th.get_value() % TAU,
                arc_center=O_pt,
                color=BLUE_B,
                stroke_width=3,
            ) if (th.get_value() % TAU) > 0.04 else VMobject()
        )
        arc_phi = always_redraw(
            lambda: Arc(
                radius=0.52,
                start_angle=0,
                angle=np.arctan2(b * np.sin(th.get_value()), a * np.cos(th.get_value())) % TAU,
                arc_center=O_pt,
                color=RED_C,
                stroke_width=3,
            ) if (np.arctan2(b * np.sin(th.get_value()), a * np.cos(th.get_value())) % TAU) > 0.04 else VMobject()
        )

        lbl_Q = always_redraw(lambda: MathTex("Q", color=BLUE_B, font_size=24).next_to(Q_dot, UR, buff=0.07))
        lbl_P = always_redraw(lambda: MathTex("P", color=YELLOW, font_size=24).next_to(P_dot, RIGHT, buff=0.1))

        r1_t = Text("1. Constructing the Eccentric Angle", font_size=22, color=ORANGE, weight=BOLD)
        r1_1 = MathTex(r"\frac{x^2}{a^2} + \frac{y^2}{b^2} = 1 \iff (a\cos\theta,\; b\sin\theta)", font_size=25, color=YELLOW)
        r1_2 = MathTex(r"\text{Auxiliary Circle: } x^2 + y^2 = a^2", font_size=25, color=BLUE_C)
        r1_3 = MathTex(r"Q = (a\cos\theta, a\sin\theta),\;\; P = (a\cos\theta, b\sin\theta)", font_size=23, color=TEAL_B)
        r1_4 = Text("CRITICAL WARNING:", font_size=20, color=RED_C, weight=BOLD)
        r1_5 = MathTex(r"\theta \neq \phi \quad \text{where } \tan\phi = \frac{b}{a}\tan\theta", font_size=27, color=RED_B)
        r1_grp = self.place_right_stack([r1_t, r1_1, r1_2, r1_3, r1_4, r1_5], buff=0.24)

        self.speak(
            "An ellipse can be parameterized cleanly as a cosine theta comma b sine theta. To see what theta actually means geometrically, we draw the auxiliary circle of radius a around the major axis.",
            anims=[Create(axes), Create(ellipse), Create(aux_circle), Create(min_circle), Write(r1_t), Write(r1_1), Write(r1_2)],
            anim_time=3.2,
        )

        self.add(ray_OQ, ray_OP, vert_QN, horiz_RP, arc_theta, arc_phi, Q_dot, R_dot, P_dot, N_dot, lbl_Q, lbl_P)
        self.speak(
            "Pick point Q on the auxiliary circle at angle theta, and drop a vertical line down to the ellipse to locate P. Notice the crucial trap: theta is the blue angle of O Q, NOT the red central angle phi of O P!",
            anims=[Write(r1_3), Write(r1_4), Write(r1_5)],
        )
        self.speak(
            "As theta sweeps all the way around the circle, P tracks vertically beneath Q, compressing every vertical coordinate by the exact constant ratio b over a.",
            anims=[th.animate.set_value(52 * DEGREES + TAU)],
            anim_time=4.5,
        )

        # Part 2: Geometric Payoff — Area & Common X-Intercept of Tangents
        self.play(FadeOut(r1_grp), FadeOut(ray_OP), FadeOut(arc_phi), FadeOut(horiz_RP), FadeOut(min_circle), FadeOut(R_dot))
        th.set_value(42 * DEGREES)

        def get_x_int():
            c = np.cos(th.get_value())
            if abs(c) < 0.25:
                return axes.c2p(4.0, 0)
            return axes.c2p(a / c, 0)

        T_dot = always_redraw(lambda: Dot(get_x_int(), color=GREEN_C, radius=0.08))
        tan_circ = always_redraw(lambda: safe_line(Q_dot.get_center(), T_dot.get_center(), color=BLUE_B, stroke_width=2.4))
        tan_ell = always_redraw(lambda: safe_line(P_dot.get_center(), T_dot.get_center(), color=YELLOW, stroke_width=2.6))

        r2_t = Text("2. Why Auxiliary Circles Matter", font_size=22, color=ORANGE, weight=BOLD)
        r2_1 = MathTex(r"\frac{PN}{QN} = \frac{b}{a} \implies \text{Area} = \frac{b}{a}(\pi a^2) = \pi ab", font_size=25, color=TEAL_B)
        r2_2 = MathTex(r"\text{Tangent at } P(\theta):\; \frac{x\cos\theta}{a} + \frac{y\sin\theta}{b} = 1", font_size=24, color=YELLOW)
        r2_3 = MathTex(r"\text{Tangent at } Q(\theta):\; \frac{x\cos\theta}{a} + \frac{y\sin\theta}{a} = 1", font_size=24, color=BLUE_B)
        r2_4 = MathTex(r"\text{Both meet } x\text{-axis at } (a\sec\theta,\, 0)!", font_size=26, color=GREEN_C)
        r2_grp = self.place_right_stack([r2_t, r2_1, r2_2, r2_3, r2_4], buff=0.28)

        self.add(T_dot, tan_circ, tan_ell)
        self.speak(
            "Because every vertical slice scales by b over a, the area of the ellipse is immediately b over a times pi a squared, which equals pi a b.",
            anims=[Write(r2_t), Write(r2_1)],
        )
        self.speak(
            "Even better, the tangent to the ellipse at P and the tangent to the auxiliary circle at Q always intersect at the exact same point on the x-axis: a secant theta comma zero!",
            anims=[Write(r2_2), Write(r2_3), Write(r2_4), th.animate.set_value(28 * DEGREES)],
            anim_time=3.5,
        )
        self.play(th.animate.set_value(58 * DEGREES), run_time=2.0)
        self.wait(0.8)


# ==============================================================================
# MODULE 4: HYPERBOLA'S ASYMPTOTES — TANGENTS AT INFINITY
# ==============================================================================
class Module04_HyperbolaAsymptotes(DeepDiveScene):
    def construct(self):
        self.setup_stage(4, "Hyperbola's Asymptotes: Tangents at Infinity")

        a, b = 1.6, 1.15
        axes = Axes(
            x_range=[-5.5, 5.5, 1],
            y_range=[-4.5, 4.5, 1],
            x_length=5.9,
            y_length=5.2,
            axis_config={"color": GREY_B, "stroke_width": 2, "include_tip": True},
        ).move_to(self.stage_center)

        # Central rectangle
        rect = Polygon(
            axes.c2p(-a, -b), axes.c2p(a, -b), axes.c2p(a, b), axes.c2p(-a, b),
            color=GREY_B, stroke_width=1.6, fill_opacity=0.06,
        )
        asym1 = axes.plot(lambda x: (b / a) * x, x_range=[-5.2, 5.2], color=TEAL_C, stroke_width=2.2)
        asym2 = axes.plot(lambda x: -(b / a) * x, x_range=[-5.2, 5.2], color=TEAL_C, stroke_width=2.2)

        hyp_r = ParametricFunction(
            lambda t: axes.c2p(a * np.cosh(t), b * np.sinh(t)),
            t_range=[-1.85, 1.85, 0.04],
            color=YELLOW,
            stroke_width=3.5,
        )
        hyp_l = ParametricFunction(
            lambda t: axes.c2p(-a * np.cosh(t), b * np.sinh(t)),
            t_range=[-1.85, 1.85, 0.04],
            color=YELLOW,
            stroke_width=3.5,
        )

        # Part 1: Vanishing vertical distance
        r1_t = Text("1. Why the Gap Vanishes", font_size=23, color=ORANGE, weight=BOLD)
        r1_1 = MathTex(r"\frac{x^2}{a^2} - \frac{y^2}{b^2} = 1 \implies y_{\text{hyp}} = \frac{b}{a}\sqrt{x^2 - a^2}", font_size=24, color=YELLOW)
        r1_2 = MathTex(r"\text{Asymptotes: } y = \pm \frac{b}{a}x", font_size=26, color=TEAL_C)
        r1_3 = MathTex(r"\Delta y = \frac{b}{a}\left(x - \sqrt{x^2 - a^2}\right)", font_size=25)
        r1_4 = MathTex(r"\Delta y = \frac{ab}{x + \sqrt{x^2 - a^2}} \xrightarrow{x \to \infty} 0", font_size=27, color=RED_B)
        r1_grp = self.place_right_stack([r1_t, r1_1, r1_2, r1_3, r1_4], buff=0.26)

        self.speak(
            "Every hyperbola is framed by a central box of width 2 a and height 2 b. Extending its diagonals creates the two asymptotes, y equals plus or minus b over a times x.",
            anims=[Create(axes), Create(rect), Create(asym1), Create(asym2), Create(hyp_r), Create(hyp_l), Write(r1_t), Write(r1_1), Write(r1_2)],
            anim_time=3.5,
        )

        x_val = ValueTracker(1.75)
        dot_h = always_redraw(lambda: Dot(axes.c2p(x_val.get_value(), (b / a) * np.sqrt(max(0.0, x_val.get_value() ** 2 - a ** 2))), color=YELLOW, radius=0.07))
        dot_a = always_redraw(lambda: Dot(axes.c2p(x_val.get_value(), (b / a) * x_val.get_value()), color=TEAL_B, radius=0.07))
        gap_seg = always_redraw(lambda: safe_line(dot_h.get_center(), dot_a.get_center(), color=RED_C, stroke_width=4))
        gap_readout = always_redraw(
            lambda: Text(
                f"x = {x_val.get_value():.2f}  |  Gap = {((b / a) * (x_val.get_value() - np.sqrt(max(0.0, x_val.get_value() ** 2 - a ** 2)))):.3f}",
                font_size=19,
                color=RED_B,
            ).next_to(axes, DOWN, buff=0.14)
        )

        self.add(gap_seg, dot_h, dot_a, gap_readout)
        self.speak(
            "To prove the curve hugs the line without touching it, rationalize the vertical gap delta y. You get a b over x plus root x squared minus a squared. Watch the red gap collapse toward zero as x grows large!",
            anims=[Write(r1_3), Write(r1_4), x_val.animate.set_value(5.1)],
            anim_time=4.2,
        )

        # Part 2: Tangent sliding into the asymptote as theta -> pi/2
        self.play(FadeOut(VGroup(r1_grp, gap_seg, dot_h, dot_a, gap_readout)), run_time=0.5)

        t_param = ValueTracker(0.15)  # parametric cosh/sinh: x = a cosh t, y = b sinh t

        def get_tangent_line():
            tv = t_param.get_value()
            # Tangent: (x/a) cosh t - (y/b) sinh t = 1
            # For plotting: if sinh t small, vertical near x = a
            ch, sh = np.cosh(tv), np.sinh(tv)
            p0 = np.array([a * ch, b * sh])
            # Direction vector along tangent: (a sinh t, b cosh t)
            d = np.array([a * sh, b * ch])
            d = d / np.linalg.norm(d)
            p1 = p0 - 4.0 * d
            p2 = p0 + 4.0 * d
            return Line(axes.c2p(*p1), axes.c2p(*p2), color=ORANGE, stroke_width=2.8)

        tan_line = always_redraw(get_tangent_line)
        tan_pt = always_redraw(lambda: Dot(axes.c2p(a * np.cosh(t_param.get_value()), b * np.sinh(t_param.get_value())), color=ORANGE, radius=0.08))

        r2_t = Text("2. Tangent at Infinity & Properties", font_size=22, color=ORANGE, weight=BOLD)
        r2_1 = MathTex(r"\text{Tangent: } \frac{x}{a}\sec\theta - \frac{y}{b}\tan\theta = 1", font_size=25)
        r2_2 = MathTex(r"\frac{x}{a} - \frac{y}{b}\sin\theta = \cos\theta \xrightarrow{\theta \to \frac{\pi}{2}} \frac{x}{a} - \frac{y}{b} = 0", font_size=23, color=ORANGE)
        r2_3 = MathTex(r"\text{Angle between asymptotes: } 2\tan^{-1}\!\left(\frac{b}{a}\right)", font_size=24, color=TEAL_B)
        r2_4 = MathTex(r"\text{Rectangular } (a = b):\;\; e = \sqrt{2},\;\; \text{angle} = 90^\circ", font_size=23, color=BLUE_B)
        r2_5 = MathTex(r"\text{Triangle area (tangent + asymptotes)} = ab\text{ (const!)}", font_size=22, color=GREEN_C)
        r2_grp = self.place_right_stack([r2_t, r2_1, r2_2, r2_3, r2_4, r2_5], buff=0.24)

        self.add(tan_line, tan_pt)
        self.speak(
            "An asymptote is literally a tangent at infinity. As the contact point slides out along the orange hyperbola branch, the tangent line rotates until it locks onto the asymptote.",
            anims=[Write(r2_t), Write(r2_1), Write(r2_2), t_param.animate.set_value(1.75)],
            anim_time=4.2,
        )
        self.speak(
            "Two famous exam facts follow immediately: for a rectangular hyperbola where a equals b, the asymptotes are perpendicular and eccentricity is root 2. And any tangent cuts off a triangle with the asymptotes of constant area a b.",
            anims=[Write(r2_3), Write(r2_4), Write(r2_5)],
        )
        self.wait(0.8)


# ==============================================================================
# MODULE 5: THE DIRECTOR CIRCLE — LOCUS OF PERPENDICULAR TANGENTS
# ==============================================================================
class Module05_DirectorCircle(DeepDiveScene):
    def construct(self):
        self.setup_stage(5, "The Director Circle: Perpendicular Tangents")

        a, b = 2.35, 1.45
        R_dir = np.sqrt(a ** 2 + b ** 2)

        axes = Axes(
            x_range=[-3.5, 3.5, 1],
            y_range=[-3.5, 3.5, 1],
            x_length=5.8,
            y_length=5.8,
            axis_config={"color": GREY_B, "stroke_width": 2, "include_tip": True},
        ).move_to(self.stage_center)

        ellipse = ParametricFunction(
            lambda t: axes.c2p(a * np.cos(t), b * np.sin(t)),
            t_range=[0, TAU, 0.04],
            color=YELLOW,
            stroke_width=3.5,
        )
        dir_circle = ParametricFunction(
            lambda t: axes.c2p(R_dir * np.cos(t), R_dir * np.sin(t)),
            t_range=[0, TAU, 0.04],
            color=TEAL_C,
            stroke_width=2.6,
        )

        # Singularity-free orthonormal normal parameterization for perpendicular tangents!
        alpha = ValueTracker(25 * DEGREES)

        def get_perp_tangent_data():
            ang = alpha.get_value()
            n1 = np.array([np.cos(ang), np.sin(ang)])
            n2 = np.array([-np.sin(ang), np.cos(ang)])
            p1 = np.sqrt((a * n1[0]) ** 2 + (b * n1[1]) ** 2)
            p2 = np.sqrt((a * n2[0]) ** 2 + (b * n2[1]) ** 2)
            T1 = np.array([(a ** 2) * n1[0] / p1, (b ** 2) * n1[1] / p1])
            T2 = np.array([(a ** 2) * n2[0] / p2, (b ** 2) * n2[1] / p2])
            P = p1 * n1 + p2 * n2
            return axes.c2p(*P), axes.c2p(*T1), axes.c2p(*T2)

        P_dot = always_redraw(lambda: Dot(get_perp_tangent_data()[0], color=RED_C, radius=0.09))
        T1_dot = always_redraw(lambda: Dot(get_perp_tangent_data()[1], color=ORANGE, radius=0.06))
        T2_dot = always_redraw(lambda: Dot(get_perp_tangent_data()[2], color=ORANGE, radius=0.06))
        tan1 = always_redraw(lambda: safe_line(get_perp_tangent_data()[0], get_perp_tangent_data()[1], color=ORANGE, stroke_width=2.6))
        tan2 = always_redraw(lambda: safe_line(get_perp_tangent_data()[0], get_perp_tangent_data()[2], color=ORANGE, stroke_width=2.6))
        right_ang = always_redraw(
            lambda: make_right_angle(
                get_perp_tangent_data()[0],
                get_perp_tangent_data()[1],
                get_perp_tangent_data()[2],
                size=0.25,
                color=RED_B,
            )
        )

        r1_t = Text("1. Algebraic Proof (Slope Form)", font_size=22, color=ORANGE, weight=BOLD)
        r1_1 = MathTex(r"\text{Tangent: } y = mx \pm \sqrt{a^2 m^2 + b^2}", font_size=25)
        r1_2 = MathTex(r"\text{Through } P(h,k):\;\; (k - mh)^2 = a^2 m^2 + b^2", font_size=24, color=BLUE_B)
        r1_3 = MathTex(r"(h^2 - a^2)m^2 - 2hkm + (k^2 - b^2) = 0", font_size=24)
        r1_4 = MathTex(r"m_1 m_2 = -1 \implies \frac{k^2 - b^2}{h^2 - a^2} = -1", font_size=26, color=YELLOW)
        r1_5 = MathTex(r"x^2 + y^2 = a^2 + b^2", font_size=32, color=TEAL_C)
        r1_box = SurroundingRectangle(r1_5, color=TEAL_C, buff=0.14)
        r1_grp = self.place_right_stack([r1_t, r1_1, r1_2, r1_3, r1_4, r1_5], buff=0.24)
        r1_box = SurroundingRectangle(r1_5, color=TEAL_C, buff=0.14)

        self.speak(
            "Where can you stand outside an ellipse so that the two tangents you draw to it meet at a perfect 90-degree angle? The locus of all such points is called the Director Circle.",
            anims=[Create(axes), Create(ellipse), Write(r1_t), Write(r1_1)],
        )

        self.add(tan1, tan2, right_ang, T1_dot, T2_dot, P_dot)
        self.speak(
            "Passing a slope-m tangent through P h, k produces a quadratic equation in m. For the two tangents to be perpendicular, Vieta's formula requires the product of roots m 1 times m 2 to equal minus 1.",
            anims=[Write(r1_2), Write(r1_3), Write(r1_4)],
        )
        self.speak(
            "Simplifying gives x squared plus y squared equals a squared plus b squared! Watch point P glide smoothly around the teal director circle while the two orange tangents stay locked at 90 degrees!",
            anims=[Create(dir_circle), Write(r1_5), Create(r1_box), alpha.animate.set_value(25 * DEGREES + TAU)],
            anim_time=5.0,
        )

        # Part 2: Comparing all 3 conics
        self.play(FadeOut(r1_grp), FadeOut(r1_box), run_time=0.5)

        r2_t = Text("2. Director Locus Across All Conics", font_size=22, color=ORANGE, weight=BOLD)
        r2_1 = MathTex(r"\text{Ellipse: } x^2 + y^2 = a^2 + b^2 \quad (\text{always real})", font_size=24, color=TEAL_C)
        r2_2 = MathTex(r"\text{Hyperbola: } x^2 + y^2 = a^2 - b^2", font_size=25, color=YELLOW)
        r2_3 = MathTex(r"\bullet\; a > b\; (e < \sqrt{2}) \to \text{Real circle}", font_size=22, color=GREEN_C)
        r2_4 = MathTex(r"\bullet\; a = b\; (e = \sqrt{2}) \to \text{Single point } (0,0)", font_size=22, color=BLUE_B)
        r2_5 = MathTex(r"\bullet\; a < b\; (e > \sqrt{2}) \to \text{No real locus!}", font_size=22, color=RED_B)
        r2_6 = MathTex(r"\text{Parabola } (y^2 = 4ax) \to \text{Directrix } (x = -a)", font_size=24, color=PURPLE_B)
        r2_grp = self.place_right_stack([r2_t, r2_1, r2_2, r2_3, r2_4, r2_5, r2_6], buff=0.22)

        self.speak(
            "Replacing b squared with minus b squared gives the hyperbola's director circle: x squared plus y squared equals a squared minus b squared. It only exists as a real circle when a exceeds b, meaning eccentricity is less than root 2.",
            anims=[Write(r2_t), Write(r2_1), Write(r2_2), Write(r2_3), Write(r2_4), Write(r2_5)],
            anim_time=4.2,
        )
        self.speak(
            "And for a parabola, the circle's radius grows to infinity, flattening into a straight line—its own directrix, x equals minus a!",
            anims=[Write(r2_6), alpha.animate.set_value(25 * DEGREES + 1.5 * TAU)],
            anim_time=3.0,
        )
        self.wait(0.8)


# ==============================================================================
# MODULE 6: OPTICAL REFLECTION PROPERTY OF CONICS
# ==============================================================================
class Module06_OpticalReflection(DeepDiveScene):
    def construct(self):
        self.setup_stage(6, "Optical Reflection Property of Conics")

        # --- CASE 1: PARABOLA ---
        axes_p = Axes(
            x_range=[-1.5, 4.8, 1],
            y_range=[-3.5, 3.5, 1],
            x_length=5.6,
            y_length=5.4,
            axis_config={"color": GREY_B, "stroke_width": 1.8, "include_tip": True},
        ).move_to(self.stage_center)

        a_p = 1.0
        parabola = ParametricFunction(
            lambda t: axes_p.c2p(a_p * t ** 2, 2 * a_p * t),
            t_range=[-1.65, 1.65, 0.04],
            color=BLUE_B,
            stroke_width=4,
        )
        F_p = axes_p.c2p(a_p, 0)
        F_dot = Dot(F_p, color=RED_C, radius=0.09)
        F_lbl = MathTex("F(a,0)", color=RED_C, font_size=23).next_to(F_dot, DOWN, buff=0.14)

        p_t = Text("1. Parabola: Parallel Rays -> Focus", font_size=22, color=ORANGE, weight=BOLD)
        p_1 = MathTex(r"y^2 = 4ax,\quad P(at^2, 2at)", font_size=25, color=BLUE_B)
        p_2 = MathTex(r"\text{Tangent meets axis at } T(-at^2, 0)", font_size=24)
        p_3 = MathTex(r"FT = a + at^2 = FP \implies \triangle FTP \text{ is isosceles!}", font_size=23, color=YELLOW)
        p_4 = MathTex(r"\angle(\text{incident}, \text{tangent}) = \angle(\text{reflected}, \text{tangent})", font_size=22, color=GREEN_C)
        p_5 = Text("Used in: Satellite dishes, Headlights", font_size=19, color=GREY_B)
        p_grp = self.place_right_stack([p_t, p_1, p_2, p_3, p_4, p_5], buff=0.25)

        self.speak(
            "Conic sections are nature's perfect mirrors. Start with a parabola y squared equals 4 a x. Because the focal distance F P equals the tangent intercept distance F T, triangle F T P is isosceles, forcing equal reflection angles.",
            anims=[Create(axes_p), Create(parabola), FadeIn(F_dot), Write(F_lbl), Write(p_t), Write(p_1), Write(p_2), Write(p_3)],
            anim_time=4.0,
        )

        # Fire 5 parallel rays bouncing to Focus
        ys = [-2.6, -1.5, 0.6, 1.6, 2.6]
        inc_rays = VGroup()
        ref_rays = VGroup()
        hit_dots = VGroup()
        for y0 in ys:
            x0 = (y0 ** 2) / (4 * a_p)
            p_start = axes_p.c2p(4.6, y0)
            p_hit = axes_p.c2p(x0, y0)
            inc_rays.add(Arrow(p_start, p_hit, buff=0, color=YELLOW, stroke_width=2.5, tip_length=0.16))
            ref_rays.add(Arrow(p_hit, F_p, buff=0.05, color=ORANGE, stroke_width=2.5, tip_length=0.16))
            hit_dots.add(Dot(p_hit, color=YELLOW, radius=0.05))

        self.speak(
            "Watch five parallel beams enter from the right. Every single ray reflects straight into the focus F! Run it in reverse with a bulb at F, and you get a parallel car headlight beam.",
            anims=[LaggedStart(*[Create(r) for r in inc_rays], lag_ratio=0.12), Write(p_4)],
            anim_time=2.2,
        )
        self.play(FadeIn(hit_dots), LaggedStart(*[Create(r) for r in ref_rays], lag_ratio=0.12), Write(p_5), run_time=1.8)
        self.wait(0.8)

        # --- CASE 2: ELLIPSE ---
        self.play(FadeOut(VGroup(axes_p, parabola, F_dot, F_lbl, inc_rays, ref_rays, hit_dots, p_grp)), run_time=0.6)

        a_e, b_e = 2.8, 2.05
        c_e = np.sqrt(a_e ** 2 - b_e ** 2)
        axes_e = Axes(
            x_range=[-3.4, 3.4, 1],
            y_range=[-2.8, 2.8, 1],
            x_length=5.8,
            y_length=4.9,
            axis_config={"color": GREY_B, "stroke_width": 1.8, "include_tip": True},
        ).move_to(self.stage_center)

        ellipse = ParametricFunction(
            lambda t: axes_e.c2p(a_e * np.cos(t), b_e * np.sin(t)),
            t_range=[0, TAU, 0.04],
            color=TEAL_C,
            stroke_width=4,
        )
        F1_e = axes_e.c2p(-c_e, 0)
        F2_e = axes_e.c2p(c_e, 0)
        dF1 = Dot(F1_e, color=RED_C, radius=0.09)
        dF2 = Dot(F2_e, color=GREEN_C, radius=0.09)
        lF1 = MathTex("F_1", color=RED_C, font_size=24).next_to(dF1, DOWN, buff=0.14)
        lF2 = MathTex("F_2", color=GREEN_C, font_size=24).next_to(dF2, DOWN, buff=0.14)

        e_t = Text("2. Ellipse: Focus to Focus", font_size=22, color=ORANGE, weight=BOLD)
        e_1 = MathTex(r"PF_1 + PF_2 = 2a \text{ (Constant optical path)}", font_size=24, color=TEAL_B)
        e_2 = MathTex(r"\text{Normal at } P \text{ bisects } \angle F_1 P F_2", font_size=25, color=YELLOW)
        e_3 = Text("Every ray emitted from F1 reflects\nstraight to F2 at the exact same time!", font_size=20, color=GREEN_C)
        e_4 = Text("Used in: Whispering galleries, Lithotripsy", font_size=19, color=GREY_B)
        e_grp = self.place_right_stack([e_t, e_1, e_2, e_3, e_4], buff=0.28)

        angles_e = [35 * DEGREES, 75 * DEGREES, 125 * DEGREES, -50 * DEGREES, -115 * DEGREES]
        e_inc = VGroup()
        e_ref = VGroup()
        for ang in angles_e:
            p_hit = axes_e.c2p(a_e * np.cos(ang), b_e * np.sin(ang))
            e_inc.add(Arrow(F1_e, p_hit, buff=0.04, color=YELLOW, stroke_width=2.4, tip_length=0.15))
            e_ref.add(Arrow(p_hit, F2_e, buff=0.05, color=GREEN_C, stroke_width=2.4, tip_length=0.15))

        # Show normal at 75 deg
        ang0 = 75 * DEGREES
        P0_e = axes_e.c2p(a_e * np.cos(ang0), b_e * np.sin(ang0))
        norm_dir = np.array([-np.cos(ang0) / a_e, -np.sin(ang0) / b_e])
        norm_dir = norm_dir / np.linalg.norm(norm_dir)
        norm_line = DashedLine(
            P0_e,
            axes_e.c2p(a_e * np.cos(ang0) + 1.4 * norm_dir[0], b_e * np.sin(ang0) + 1.4 * norm_dir[1]),
            color=WHITE,
            stroke_width=2.2,
        )

        self.speak(
            "In an ellipse, the sum of focal distances P F 1 plus P F 2 is constant. By Fermat's principle, the normal at any point P bisects angle F 1 P F 2.",
            anims=[Create(axes_e), Create(ellipse), FadeIn(dF1, dF2), Write(lF1), Write(lF2), Write(e_t), Write(e_1), Write(e_2)],
            anim_time=3.5,
        )
        self.speak(
            "So every single ray emitted from focus F 1 bounces off the elliptical wall and converges precisely at focus F 2—the exact physics behind whispering galleries and kidney-stone lithotripsy.",
            anims=[LaggedStart(*[Create(r) for r in e_inc], lag_ratio=0.1), Create(norm_line), Write(e_3)],
            anim_time=2.5,
        )
        self.play(LaggedStart(*[Create(r) for r in e_ref], lag_ratio=0.1), Write(e_4), run_time=1.8)
        self.wait(0.8)

        # --- CASE 3: HYPERBOLA ---
        self.play(FadeOut(VGroup(axes_e, ellipse, dF1, dF2, lF1, lF2, e_inc, e_ref, norm_line, e_grp)), run_time=0.6)

        a_h, b_h = 1.35, 1.35
        c_h = np.sqrt(a_h ** 2 + b_h ** 2)
        axes_h = Axes(
            x_range=[-3.5, 3.8, 1],
            y_range=[-3.2, 3.2, 1],
            x_length=5.8,
            y_length=5.2,
            axis_config={"color": GREY_B, "stroke_width": 1.8, "include_tip": True},
        ).move_to(self.stage_center)

        hyp_r = ParametricFunction(
            lambda t: axes_h.c2p(a_h * np.cosh(t), b_h * np.sinh(t)),
            t_range=[-1.45, 1.45, 0.04],
            color=PURPLE_B,
            stroke_width=4,
        )
        hyp_l = ParametricFunction(
            lambda t: axes_h.c2p(-a_h * np.cosh(t), b_h * np.sinh(t)),
            t_range=[-1.45, 1.45, 0.04],
            color=GREY_C,
            stroke_width=2,
        )

        F1_h = np.array([-c_h, 0.0])
        F2_h = np.array([c_h, 0.0])
        dF1h = Dot(axes_h.c2p(*F1_h), color=GREEN_C, radius=0.09)
        dF2h = Dot(axes_h.c2p(*F2_h), color=RED_C, radius=0.09)
        lF1h = MathTex("F_1", color=GREEN_C, font_size=24).next_to(dF1h, DOWN, buff=0.14)
        lF2h = MathTex("F_2", color=RED_C, font_size=24).next_to(dF2h, DOWN, buff=0.14)

        h_t = Text("3. Hyperbola: Aim at F2 -> Hit F1", font_size=22, color=ORANGE, weight=BOLD)
        h_1 = MathTex(r"|PF_1 - PF_2| = 2a", font_size=26, color=PURPLE_B)
        h_2 = MathTex(r"\text{Tangent at } P \text{ bisects } \angle F_1 P F_2 \text{ internally}", font_size=23, color=YELLOW)
        h_3 = Text("An exterior ray aimed at focus F2\nreflects off the convex branch straight to F1!", font_size=20, color=GREEN_C)
        h_4 = Text("Used in: Cassegrain Reflecting Telescopes", font_size=19, color=GREY_B)
        h_grp = self.place_right_stack([h_t, h_1, h_2, h_3, h_4], buff=0.28)

        ts_h = [-1.05, -0.5, 0.55, 1.05]
        h_inc = VGroup()
        h_aim = VGroup()
        h_ref = VGroup()
        for tv in ts_h:
            P_xy = np.array([a_h * np.cosh(tv), b_h * np.sinh(tv)])
            u = P_xy - F2_h
            u = u / np.linalg.norm(u)
            S_xy = P_xy + 1.65 * u  # exterior start point aimed straight at F2
            h_inc.add(Arrow(axes_h.c2p(*S_xy), axes_h.c2p(*P_xy), buff=0, color=YELLOW, stroke_width=2.4, tip_length=0.15))
            h_aim.add(DashedLine(axes_h.c2p(*P_xy), axes_h.c2p(*F2_h), color=RED_B, stroke_width=1.6))
            h_ref.add(Arrow(axes_h.c2p(*P_xy), axes_h.c2p(*F1_h), buff=0.05, color=GREEN_C, stroke_width=2.4, tip_length=0.15))

        self.speak(
            "Finally, for a hyperbola, the difference of focal distances is constant, so the tangent internally bisects angle F 1 P F 2.",
            anims=[Create(axes_h), Create(hyp_l), Create(hyp_r), FadeIn(dF1h, dF2h), Write(lF1h), Write(lF2h), Write(h_t), Write(h_1), Write(h_2)],
            anim_time=3.5,
        )
        self.speak(
            "Any exterior light ray aimed directly toward the hidden focus F 2 bounces off the outer hyperbolic mirror straight into focus F 1! Astronomers pair a parabola and hyperbola this way inside Cassegrain telescopes.",
            anims=[LaggedStart(*[Create(r) for r in h_inc], lag_ratio=0.12), Create(h_aim), Write(h_3)],
            anim_time=3.0,
        )
        self.play(LaggedStart(*[Create(r) for r in h_ref], lag_ratio=0.12), Write(h_4), run_time=1.8)
        self.wait(1.0)
'''


def main():
    script_file = "coordinate_geometry_deep_dives.py"
    with open(script_file, "w", encoding="utf-8") as f:
        f.write(MANIM_SCRIPT.lstrip())

    out_dir = "final_videos"
    os.makedirs(out_dir, exist_ok=True)
    log_path = "log_render.txt"

    with open(log_path, "w", encoding="utf-8") as logf:
        def log(msg):
            print(msg, flush=True)
            logf.write(msg + "\n")
            logf.flush()

        log(f"Starting Coordinate Geometry Deep Dives render | Quality={QUALITY} | Modules={MODULES_TO_RENDER}")

        for idx in MODULES_TO_RENDER:
            if idx not in SCENE_MAP:
                continue
            scene_name, out_name = SCENE_MAP[idx]
            t0 = time.time()
            log(f"\n--- Rendering Module {idx}: {scene_name} ---")
            cmd = ["manim", QUALITY, script_file, scene_name]
            res = subprocess.run(cmd)
            elapsed = time.time() - t0
            if res.returncode != 0:
                log(f"ERROR rendering {scene_name} (exit code {res.returncode}) after {elapsed:.1f}s")
                sys.exit(res.returncode)

            # Locate rendered mp4 and move to final_videos/ to avoid duplicate artifact uploads
            matches = glob.glob(f"media/videos/coordinate_geometry_deep_dives/**/{scene_name}.mp4", recursive=True)
            matches = [m for m in matches if "partial_movie_files" not in m]
            if matches:
                dest = os.path.join(out_dir, out_name)
                shutil.move(matches[0], dest)
                size_mb = os.path.getsize(dest) / (1024 * 1024)
                log(f"SUCCESS: {dest} ({size_mb:.2f} MB) in {elapsed:.1f}s")
            else:
                log(f"WARNING: Could not find output MP4 for {scene_name}")

        # Clean up intermediate media folder so only clean final MP4s are uploaded
        if os.path.exists("media"):
            shutil.rmtree("media", ignore_errors=True)
        log("\nAll requested modules completed successfully!")


if __name__ == "__main__":
    main()
