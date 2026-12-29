import asyncio
import glob
import hashlib
import math
import os
import shutil
import subprocess
import sys
import time
import numpy as np
from manim import *

# =============================================================================
# GLOBAL CONFIGURATION
# =============================================================================
# Change to "en-IN-PrabhatNeural" if you prefer an Indian English narrator voice
VOICE = "en-US-AndrewNeural"
AUDIO_CACHE_DIR = "audio_cache"
FINAL_VIDEO_DIR = "final_videos"
BG_COLOR = "#0F172A"  # Deep slate navy for crisp contrast


# =============================================================================
# AUDIO / TTS UTILITIES (edge-tts + ffprobe)
# =============================================================================
async def _synthesize_edge_tts(text: str, output_path: str, voice: str) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text=text, voice=voice, rate="-3%")
    await communicate.save(output_path)


def generate_tts_audio(text: str, voice: str = VOICE) -> str:
    os.makedirs(AUDIO_CACHE_DIR, exist_ok=True)
    key = hashlib.md5(f"{voice}::{text}".encode("utf-8")).hexdigest()[:14]
    out_path = os.path.join(AUDIO_CACHE_DIR, f"tts_{key}.mp3")

    if os.path.exists(out_path) and os.path.getsize(out_path) > 500:
        return out_path

    for attempt in range(3):
        try:
            asyncio.run(_synthesize_edge_tts(text, out_path, voice))
            if os.path.exists(out_path) and os.path.getsize(out_path) > 500:
                return out_path
        except Exception as exc:
            print(f"[TTS Retry {attempt + 1}/3] {exc}", flush=True)
            try:
                subprocess.run(
                    [
                        "edge-tts",
                        "--voice",
                        voice,
                        "--rate=-3%",
                        "--text",
                        text,
                        "--write-media",
                        out_path,
                    ],
                    check=True,
                    capture_output=True,
                )
                if os.path.exists(out_path) and os.path.getsize(out_path) > 500:
                    return out_path
            except Exception as cli_exc:
                print(f"[TTS CLI fallback failed] {cli_exc}", flush=True)
                time.sleep(1.5)

    return ""


def get_audio_duration(filepath: str, fallback_text: str = "") -> float:
    if filepath and os.path.exists(filepath):
        try:
            res = subprocess.run(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=noprint_wrappers=1:nokey=1",
                    filepath,
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            dur = float(res.stdout.strip())
            if dur > 0.1:
                return dur
        except Exception as exc:
            print(f"[ffprobe warning] {exc}", flush=True)

    word_count = max(len(fallback_text.split()), 6)
    return max(2.5, word_count * 0.42)


# =============================================================================
# GEOMETRY & LAYOUT HELPERS
# =============================================================================
def make_right_angle_mark(
    vertex: np.ndarray,
    pt1: np.ndarray,
    pt2: np.ndarray,
    size: float = 0.22,
    color=YELLOW,
    stroke_width: float = 2.5,
) -> VMobject:
    """Draws a crisp right-angle elbow guaranteed to sit inside the two rays."""
    v1 = pt1 - vertex
    v2 = pt2 - vertex
    n1 = np.linalg.norm(v1)
    n2 = np.linalg.norm(v2)
    if n1 < 1e-6 or n2 < 1e-6:
        return VMobject()
    u1 = v1 / n1
    u2 = v2 / n2
    c1 = vertex + u1 * size
    c2 = vertex + u1 * size + u2 * size
    c3 = vertex + u2 * size
    mark = VMobject(color=color, stroke_width=stroke_width)
    mark.set_points_as_corners([c1, c2, c3])
    return mark


def fit_to_width(mob: Mobject, max_width: float = 5.9) -> Mobject:
    if mob.width > max_width:
        mob.scale_to_fit_width(max_width)
    return mob


def boxed_formula(mob: Mobject, color=YELLOW, buff: float = 0.16) -> VGroup:
    box = RoundedRectangle(
        width=mob.width + 2 * buff,
        height=mob.height + 2 * buff,
        corner_radius=0.12,
        stroke_color=color,
        stroke_width=2.2,
        fill_color=color,
        fill_opacity=0.10,
    ).move_to(mob)
    return VGroup(box, mob)


# =============================================================================
# BASE NARRATION SCENE
# =============================================================================
class NarrationScene(Scene):
    def setup(self):
        self.camera.background_color = BG_COLOR
        self.right_panel_items = VGroup()

    def build_header(self, title: str, subtitle: str) -> VGroup:
        t = Text(title, font_size=30, weight=BOLD, color=WHITE)
        s = Text(subtitle, font_size=18, color=BLUE_C)
        t.to_edge(UP, buff=0.22).to_edge(LEFT, buff=0.5)
        s.next_to(t, DOWN, aligned_edge=LEFT, buff=0.06)
        divider = Line(
            LEFT * 6.7, RIGHT * 6.7, stroke_width=1.4, color=GREY_C
        ).next_to(s, DOWN, buff=0.14)
        divider.set_x(0)
        return VGroup(t, s, divider)

    def make_left_axes(
        self,
        x_range=(-4, 6, 1),
        y_range=(-3, 6, 1),
        x_length=5.7,
        y_length=5.2,
    ) -> tuple:
        axes = Axes(
            x_range=list(x_range),
            y_range=list(y_range),
            x_length=x_length,
            y_length=y_length,
            axis_config={
                "color": GREY_B,
                "include_tip": True,
                "tip_length": 0.18,
                "stroke_width": 2.0,
                "include_numbers": False,
            },
        )
        axes.move_to(LEFT * 3.45 + DOWN * 0.45)
        x_lbl = MathTex("x", font_size=26, color=GREY_A).next_to(
            axes.x_axis.get_end(), RIGHT, buff=0.1
        )
        y_lbl = MathTex("y", font_size=26, color=GREY_A).next_to(
            axes.y_axis.get_end(), UP, buff=0.1
        )
        return axes, VGroup(x_lbl, y_lbl)

    def place_right_stack(self, *items, buff: float = 0.28, max_width: float = 5.9) -> VGroup:
        group = VGroup(*items).arrange(DOWN, aligned_edge=LEFT, buff=buff)
        fit_to_width(group, max_width=max_width)
        if group.height > 5.4:
            group.scale_to_fit_height(5.4)
        group.move_to(RIGHT * 3.4 + DOWN * 0.4)
        return group

    def speak(
        self,
        text: str,
        *animations,
        run_time: float = None,
        post_wait: float = 0.35,
    ):
        audio_path = generate_tts_audio(text)
        duration = get_audio_duration(audio_path, fallback_text=text)

        if audio_path and os.path.exists(audio_path):
            self.add_sound(audio_path)

        if animations:
            if run_time is None:
                rt = min(max(duration * 0.72, 0.8), 2.6)
            else:
                rt = run_time
            self.play(*animations, run_time=rt)
            remaining = duration - rt
            if remaining > 0.05:
                self.wait(remaining)
        else:
            self.wait(duration)

        if post_wait > 0:
            self.wait(post_wait)


# =============================================================================
# MODULE 1 (TYPE 3): ANGLE BETWEEN TWO LINES & EQUI-INCLINED LINES
# =============================================================================
class SL_Type3_AngleBetweenLines(NarrationScene):
    def construct(self):
        header = self.build_header(
            "Type 3: Angle Between Two Lines",
            "From Class 9 Exterior Angle Theorem to JEE Equi-inclined Lines & Traps",
        )
        self.speak(
            "Welcome to Type 3 of Straight Lines: finding the angle between any two lines. "
            "Instead of memorizing a scary formula, let us derive it using a simple Class 9 triangle rule.",
            FadeIn(header),
        )

        axes, axis_lbls = self.make_left_axes(
            x_range=(-2.5, 4.5, 1), y_range=(-1.5, 4.0, 1)
        )
        self.play(Create(axes), FadeIn(axis_lbls), run_time=1.0)

        # Line 1: y = 0.5(x + 1), crosses x-axis at A(-1, 0), slope m1 = 0.5
        # Line 2: y = 2(x - 1), crosses x-axis at B(1, 0), slope m2 = 2.0
        # Intersection P(5/3, 4/3)
        pt_A = axes.c2p(-1, 0)
        pt_B = axes.c2p(1, 0)
        pt_P = axes.c2p(5 / 3, 4 / 3)

        line1 = Line(axes.c2p(-2.2, -0.6), axes.c2p(4.0, 2.5), color=BLUE_C, stroke_width=3.2)
        line2 = Line(axes.c2p(0.4, -1.2), axes.c2p(2.9, 3.8), color=ORANGE, stroke_width=3.2)

        lbl_l1 = MathTex(r"L_1: m_1 = \tan\theta_1", font_size=24, color=BLUE_C).next_to(
            axes.c2p(3.3, 2.15), UP, buff=0.12
        )
        lbl_l2 = MathTex(r"L_2: m_2 = \tan\theta_2", font_size=24, color=ORANGE).next_to(
            axes.c2p(2.5, 3.2), LEFT, buff=0.12
        )

        dot_A = Dot(pt_A, color=WHITE, radius=0.06)
        dot_B = Dot(pt_B, color=WHITE, radius=0.06)
        dot_P = Dot(pt_P, color=YELLOW, radius=0.075)
        lbl_A = MathTex("A", font_size=24).next_to(dot_A, DOWN, buff=0.12)
        lbl_B = MathTex("B", font_size=24).next_to(dot_B, DOWN, buff=0.12)
        lbl_P = MathTex("P", font_size=24, color=YELLOW).next_to(dot_P, UP + LEFT, buff=0.12)

        # Compute actual visual angles on screen
        ang1 = math.atan2(pt_P[1] - pt_A[1], pt_P[0] - pt_A[0])
        ang2 = math.atan2(pt_P[1] - pt_B[1], pt_P[0] - pt_B[0])

        arc_t1 = Arc(radius=0.55, start_angle=0, angle=ang1, arc_center=pt_A, color=BLUE_C)
        txt_t1 = MathTex(r"\theta_1", font_size=24, color=BLUE_C).move_to(
            pt_A + np.array([0.82 * math.cos(ang1 / 2), 0.82 * math.sin(ang1 / 2), 0])
        )

        arc_t2 = Arc(radius=0.48, start_angle=0, angle=ang2, arc_center=pt_B, color=ORANGE)
        txt_t2 = MathTex(r"\theta_2", font_size=24, color=ORANGE).move_to(
            pt_B + np.array([0.75 * math.cos(ang2 / 2), 0.75 * math.sin(ang2 / 2), 0])
        )

        arc_theta = Arc(
            radius=0.55,
            start_angle=ang1 + PI,
            angle=(ang2 - ang1),
            arc_center=pt_P,
            color=YELLOW,
            stroke_width=3.5,
        )
        mid_p = ang1 + PI + (ang2 - ang1) / 2
        txt_theta = MathTex(r"\theta", font_size=26, color=YELLOW).move_to(
            pt_P + np.array([0.85 * math.cos(mid_p), 0.85 * math.sin(mid_p), 0])
        )

        tri_fill = Polygon(pt_A, pt_B, pt_P, fill_color=YELLOW, fill_opacity=0.14, stroke_width=0)

        self.speak(
            "Draw two lines L1 and L2 meeting at point P. "
            "Their angles with the positive x-axis are theta 1 and theta 2, "
            "so their slopes are simply m1 equals tan theta 1 and m2 equals tan theta 2.",
            Create(line1),
            Create(line2),
            FadeIn(lbl_l1, lbl_l2, dot_A, dot_B, dot_P, lbl_A, lbl_B, lbl_P),
            Create(arc_t1),
            Create(arc_t2),
            FadeIn(txt_t1, txt_t2),
        )

        # Act 2: Derivation on right side
        s1_title = Text("Act 1: Visual Proof (Class 9 + Trig)", font_size=24, weight=BOLD, color=YELLOW)
        s1_eq1 = MathTex(r"\text{In } \triangle APB, \text{ exterior angle: } \theta_2 = \theta_1 + \theta", font_size=26)
        s1_eq2 = MathTex(r"\implies \theta = \theta_2 - \theta_1", font_size=28, color=YELLOW)
        s1_eq3 = MathTex(r"\tan\theta = \tan(\theta_2 - \theta_1) = \frac{\tan\theta_2 - \tan\theta_1}{1 + \tan\theta_1 \tan\theta_2}", font_size=25)
        s1_eq4 = MathTex(r"\tan\theta = \left|\frac{m_2 - m_1}{1 + m_1 m_2}\right|", font_size=34, color=GREEN_C)
        s1_box = boxed_formula(s1_eq4, color=GREEN_C)
        s1_note = Text(
            "Modulus | . | ensures the acute angle (0° to 90°).\nObtuse angle is simply 180° - θ.",
            font_size=18,
            color=GREY_A,
            line_spacing=1.2,
        )
        right1 = self.place_right_stack(s1_title, s1_eq1, s1_eq2, s1_eq3, s1_box, s1_note, buff=0.25)

        self.speak(
            "Look at triangle A P B. By the Class 9 exterior angle theorem, "
            "the outside angle theta 2 equals the sum of the two opposite inside angles, theta 1 plus theta. "
            "So the angle between the two lines is simply theta 2 minus theta 1.",
            FadeIn(tri_fill),
            Create(arc_theta),
            FadeIn(txt_theta, s1_title, s1_eq1, s1_eq2),
        )

        self.speak(
            "Now take tangent on both sides and use the subtraction identity for tan of theta 2 minus theta 1. "
            "Replace tan theta 1 with m1 and tan theta 2 with m2. "
            "Adding absolute value bars guarantees the acute angle between zero and ninety degrees.",
            Write(s1_eq3),
            FadeIn(s1_box, s1_note),
        )

        # Act 3: Why modulus gives TWO lines through a fixed point P(2, 2)
        left_act1 = VGroup(
            line1, line2, lbl_l1, lbl_l2, dot_A, dot_B, dot_P, lbl_A, lbl_B, lbl_P,
            arc_t1, arc_t2, txt_t1, txt_t2, arc_theta, txt_theta, tri_fill
        )
        self.play(FadeOut(left_act1), FadeOut(right1), run_time=0.8)

        # Base line: y = 0.5x + 1 (passes through (2, 2), slope 1/2) -> wait let's put P(2,2) OUTSIDE base line y = 0.5x - 0.5
        base_line = Line(axes.c2p(-2, -1.5), axes.c2p(4.4, 1.7), color=GREY_A, stroke_width=3.0)
        base_lbl = MathTex(r"L: x - 2y = 1 \; (m_1 = \tfrac{1}{2})", font_size=22, color=GREY_A).next_to(
            axes.c2p(2.6, 0.7), DOWN, buff=0.22
        )
        fixed_P = axes.c2p(1.5, 2.2)
        dot_fixed = Dot(fixed_P, color=YELLOW, radius=0.08)
        lbl_fixed = MathTex("P(x_1, y_1)", font_size=24, color=YELLOW).next_to(dot_fixed, UP + LEFT, buff=0.1)

        # Two lines through P(1.5, 2.2) making 45 deg with slope 0.5 => slopes 3 and -1/3
        # In screen coords, axes might have slight aspect ratio difference, so compute using c2p
        line_plus = Line(axes.c2p(0.5, -0.8), axes.c2p(2.1, 4.0), color=GREEN_C, stroke_width=3.2)
        line_minus = Line(axes.c2p(-1.5, 3.2), axes.c2p(4.5, 1.2), color=RED_C, stroke_width=3.2)

        # Rotating ray animation at P
        base_dir_angle = math.atan2(
            axes.c2p(2, 0.5)[1] - axes.c2p(0, -0.5)[1],
            axes.c2p(2, 0.5)[0] - axes.c2p(0, -0.5)[0],
        )
        rot_tracker = ValueTracker(0.0)
        rot_line = always_redraw(
            lambda: Line(
                fixed_P - 2.0 * np.array([math.cos(base_dir_angle + rot_tracker.get_value()), math.sin(base_dir_angle + rot_tracker.get_value()), 0]),
                fixed_P + 2.0 * np.array([math.cos(base_dir_angle + rot_tracker.get_value()), math.sin(base_dir_angle + rot_tracker.get_value()), 0]),
                color=YELLOW,
                stroke_width=2.6,
            )
        )

        s2_title = Text("Act 2: Why Two Lines Pass Through P?", font_size=24, weight=BOLD, color=YELLOW)
        s2_eq1 = MathTex(r"\frac{m - m_1}{1 + m m_1} = +\tan 45^\circ \quad \text{or} \quad -\tan 45^\circ", font_size=24)
        s2_t1 = Text("1. Rotate +45° (anticlockwise) -> slope m = 3", font_size=20, color=GREEN_C)
        s2_t2 = Text("2. Rotate -45° (clockwise)     -> slope m = -1/3", font_size=20, color=RED_C)
        s2_note = Text(
            "Both lines pass through the exact same point P!\nBonus: for 45°, the two lines are always perpendicular (3 × -1/3 = -1).",
            font_size=18,
            color=BLUE_C,
            line_spacing=1.2,
        )
        right2 = self.place_right_stack(s2_title, s2_eq1, s2_t1, s2_t2, s2_note, buff=0.28)

        self.speak(
            "Here is a point that confuses many students. When you remove the modulus sign, "
            "you get plus tan theta and minus tan theta. Does that mean two different lines can both pass through the same point P?",
            Create(base_line),
            FadeIn(base_lbl, dot_fixed, lbl_fixed, s2_title, s2_eq1),
        )

        self.play(Create(rot_line), run_time=0.6)
        self.speak(
            "Watch closely! Standing at point P, start parallel to line L. "
            "Tilt forty-five degrees anticlockwise, and you get the first green line with slope 3.",
            rot_tracker.animate.set_value(PI / 4),
            FadeIn(line_plus, s2_t1),
            run_time=1.8,
        )
        self.speak(
            "Now tilt forty-five degrees clockwise instead, and you get the second red line with slope minus one-third. "
            "Both lines satisfy point P, and both make forty-five degrees with line L.",
            rot_tracker.animate.set_value(-PI / 4),
            FadeIn(line_minus, s2_t2, s2_note),
            run_time=1.8,
        )

        # Act 4: JEE Classic Trap (Missing Vertical Line)
        self.play(
            FadeOut(base_line, base_lbl, dot_fixed, lbl_fixed, line_plus, line_minus, rot_line, right2),
            run_time=0.8,
        )

        # Base line y = x (m = 1), point (1, 2), angle 45 deg => y = 2 (m=0) and x = 1 (m=infinity)
        trap_base = Line(axes.c2p(-1.5, -1.5), axes.c2p(3.8, 3.8), color=BLUE_C, stroke_width=3.0)
        trap_base_lbl = MathTex(r"y = x \; (m_1 = 1)", font_size=22, color=BLUE_C).next_to(
            axes.c2p(3.0, 3.0), RIGHT, buff=0.12
        )
        p_trap = axes.c2p(1, 2)
        dot_trap = Dot(p_trap, color=YELLOW, radius=0.08)
        lbl_trap = MathTex("P(1, 2)", font_size=22, color=YELLOW).next_to(dot_trap, UP + LEFT, buff=0.1)

        horiz_line = Line(axes.c2p(-2.2, 2), axes.c2p(4.2, 2), color=GREEN_C, stroke_width=3.2)
        vert_line = Line(axes.c2p(1, -1.3), axes.c2p(1, 3.8), color=RED_C, stroke_width=3.4)
        lbl_h = MathTex("y = 2", font_size=24, color=GREEN_C).next_to(axes.c2p(3.6, 2), UP, buff=0.1)
        lbl_v = MathTex("x = 1", font_size=24, color=RED_C).next_to(axes.c2p(1, 3.5), RIGHT, buff=0.1)

        s3_title = Text("Act 3: The Famous JEE Trap!", font_size=25, weight=BOLD, color=RED_C)
        s3_p = Text("Lines through P(1, 2) at 45° to y = x (m = 1):", font_size=20, color=WHITE)
        s3_eq1 = MathTex(r"\text{Case } (-): \frac{m - 1}{1 + m} = -1 \implies m = 0 \implies y = 2", font_size=23, color=GREEN_C)
        s3_eq2 = MathTex(r"\text{Case } (+): \frac{m - 1}{1 + m} = +1 \implies -1 = 1 \text{ (vanishes!)}", font_size=23, color=RED_C)
        s3_fix = boxed_formula(
            MathTex(r"\text{Missing line is VERTICAL: } m \to \infty \implies x = 1", font_size=24, color=YELLOW),
            color=YELLOW,
        )
        right3 = self.place_right_stack(s3_title, s3_p, s3_eq1, s3_eq2, s3_fix, buff=0.28)

        self.speak(
            "Finally, watch out for this famous JEE trap. Suppose you need lines through 1 comma 2 at forty-five degrees to y equals x. "
            "The minus case gives m equals zero, the green horizontal line y equals 2.",
            Create(trap_base),
            FadeIn(trap_base_lbl, dot_trap, lbl_trap, s3_title, s3_p),
            Create(horiz_line),
            FadeIn(lbl_h, s3_eq1),
        )
        self.speak(
            "But in the plus case, m cancels completely! Algebra did not fail—it is telling you the second line has infinite slope. "
            "Whenever one slope vanishes in JEE, immediately check for the vertical line x equals x1—here, x equals 1.",
            Write(s3_eq2),
            Create(vert_line),
            FadeIn(lbl_v, s3_fix),
            post_wait=1.0,
        )


# =============================================================================
# MODULE 2 (TYPE 4): PARAMETRIC / SYMMETRIC DISTANCE FORM OF A LINE
# =============================================================================
class SL_Type4_ParametricForm(NarrationScene):
    def construct(self):
        header = self.build_header(
            "Type 4: Parametric (Distance) Form of a Line",
            "Walking Along a Slanted Line Using Simple Right-Triangle Trigonometry",
        )
        self.speak(
            "Welcome to Type 4: the Parametric or Distance Form of a straight line. "
            "Whenever a JEE question mentions walking a specific distance along a slanted line, this is your fastest weapon.",
            FadeIn(header),
        )

        axes, axis_lbls = self.make_left_axes(
            x_range=(-2.5, 6.5, 1), y_range=(-2.0, 5.5, 1)
        )
        self.play(Create(axes), FadeIn(axis_lbls), run_time=1.0)

        # Anchor A(1, 1), angle theta with cos=0.8, sin=0.6 (3-4-5 right triangle)
        x1, y1 = 1.0, 1.0
        cos_t, sin_t = 0.8, 0.6

        full_line = Line(
            axes.c2p(x1 - 3.2 * cos_t, y1 - 3.2 * sin_t),
            axes.c2p(x1 + 5.6 * cos_t, y1 + 5.6 * sin_t),
            color=BLUE_D,
            stroke_width=2.6,
        )
        dot_A = Dot(axes.c2p(x1, y1), color=YELLOW, radius=0.085)
        lbl_A = MathTex("A(x_1, y_1)", font_size=24, color=YELLOW).next_to(dot_A, UP + LEFT, buff=0.1)

        r_val = ValueTracker(3.0)

        def get_P():
            r = r_val.get_value()
            return axes.c2p(x1 + r * cos_t, y1 + r * sin_t)

        def get_C():
            r = r_val.get_value()
            return axes.c2p(x1 + r * cos_t, y1)

        dot_P = always_redraw(lambda: Dot(get_P(), color=GREEN_C if r_val.get_value() >= 0 else RED_C, radius=0.085))
        lbl_P = always_redraw(
            lambda: MathTex("P(x, y)", font_size=24, color=GREEN_C if r_val.get_value() >= 0 else RED_C).next_to(
                get_P(), UP + RIGHT if r_val.get_value() >= 0 else DOWN + LEFT, buff=0.1
            )
        )
        seg_AP = always_redraw(
            lambda: Line(
                axes.c2p(x1, y1),
                get_P(),
                color=GREEN_C if r_val.get_value() >= 0 else RED_C,
                stroke_width=4.0,
            )
        )
        horiz_leg = always_redraw(lambda: DashedLine(axes.c2p(x1, y1), get_C(), color=ORANGE, dash_length=0.1))
        vert_leg = always_redraw(lambda: DashedLine(get_C(), get_P(), color=TEAL_C, dash_length=0.1))
        rt_mark = always_redraw(lambda: make_right_angle_mark(get_C(), axes.c2p(x1, y1), get_P(), size=0.18, color=WHITE))

        r_readout = always_redraw(
            lambda: VGroup(
                MathTex("r =", font_size=26, color=YELLOW),
                DecimalNumber(
                    r_val.get_value(),
                    num_decimal_places=2,
                    include_sign=True,
                    font_size=26,
                    color=GREEN_C if r_val.get_value() >= 0 else RED_C,
                ),
            ).arrange(RIGHT, buff=0.12).move_to(axes.c2p(-0.5, 4.6))
        )

        # Static labels for initial r = 3.0 proof
        dx_lbl = MathTex(r"r\cos\theta", font_size=24, color=ORANGE).next_to(axes.c2p(2.2, 1.0), DOWN, buff=0.12)
        dy_lbl = MathTex(r"r\sin\theta", font_size=24, color=TEAL_C).next_to(axes.c2p(3.4, 1.9), RIGHT, buff=0.12)
        r_lbl = MathTex("r", font_size=26, color=GREEN_C).move_to(axes.c2p(2.05, 2.08))

        ang_screen = math.atan2(
            axes.c2p(x1 + cos_t, y1 + sin_t)[1] - axes.c2p(x1, y1)[1],
            axes.c2p(x1 + cos_t, y1 + sin_t)[0] - axes.c2p(x1, y1)[0],
        )
        arc_t = Arc(radius=0.52, start_angle=0, angle=ang_screen, arc_center=axes.c2p(x1, y1), color=YELLOW)
        txt_t = MathTex(r"\theta", font_size=24, color=YELLOW).move_to(
            axes.c2p(x1, y1) + np.array([0.76 * math.cos(ang_screen / 2), 0.76 * math.sin(ang_screen / 2), 0])
        )

        self.speak(
            "Start at a known point A with coordinates x1, y1. "
            "Draw a line tilted at an angle theta with the positive x-axis, and walk a distance r along it to reach point P.",
            Create(full_line),
            FadeIn(dot_A, lbl_A, seg_AP, dot_P, lbl_P, r_readout),
        )

        s1_title = Text("Act 1: Proof from a Right Triangle", font_size=24, weight=BOLD, color=YELLOW)
        s1_eq1 = MathTex(r"\cos\theta = \frac{x - x_1}{r} \implies x = x_1 + r\cos\theta", font_size=26, color=ORANGE)
        s1_eq2 = MathTex(r"\sin\theta = \frac{y - y_1}{r} \implies y = y_1 + r\sin\theta", font_size=26, color=TEAL_C)
        s1_eq3 = boxed_formula(
            MathTex(r"\frac{x - x_1}{\cos\theta} = \frac{y - y_1}{\sin\theta} = r", font_size=32, color=GREEN_C),
            color=GREEN_C,
        )
        s1_note = Text(
            "Here r is a SIGNED distance from A:\n• r > 0 moves forward (upward along θ)\n• r < 0 moves backward (opposite direction)",
            font_size=19,
            color=GREY_A,
            line_spacing=1.25,
        )
        right1 = self.place_right_stack(s1_title, s1_eq1, s1_eq2, s1_eq3, s1_note, buff=0.28)

        self.speak(
            "Drop a right-angled triangle under segment A P. "
            "From Class 10 trigonometry, the horizontal step is r cos theta, and the vertical step is r sin theta. "
            "Adding them to x1 and y1 immediately gives the coordinates of P!",
            Create(horiz_leg),
            Create(vert_leg),
            FadeIn(rt_mark, arc_t, txt_t, dx_lbl, dy_lbl, r_lbl, s1_title, s1_eq1, s1_eq2),
        )
        self.speak(
            "Rearranging for r gives the famous symmetric form: x minus x1 over cos theta, equals y minus y1 over sin theta, equals r.",
            FadeIn(s1_eq3, s1_note),
        )

        # Act 2: Dynamic sweep showing +r and -r
        self.play(FadeOut(dx_lbl, dy_lbl, r_lbl, arc_t, txt_t), run_time=0.5)
        self.speak(
            "Watch what happens as r changes continuously. For positive r, point P moves forward along angle theta.",
            r_val.animate.set_value(4.5),
            run_time=1.8,
        )
        self.speak(
            "When r crosses zero and becomes negative, point P slides backward on the exact same line! "
            "That is why one equation gives BOTH points at distance 2 from A—just plug in r equals plus 2 and minus 2.",
            r_val.animate.set_value(-2.5),
            run_time=2.4,
        )

        # Act 3: JEE Application — Finding distance along a slanted line to another line
        self.play(FadeOut(right1), run_time=0.6)

        # Target line: x + y = 7 -> passes through (1, 6), (6, 1)
        # Intersection with (1 + 0.8r, 1 + 0.6r): 2 + 1.4r = 7 => r = 25/7 ≈ 3.5714
        r_hit = 25.0 / 7.0
        target_line = Line(axes.c2p(1.5, 5.5), axes.c2p(6.5, 0.5), color=PINK, stroke_width=3.2)
        target_lbl = MathTex("x + y = 7", font_size=24, color=PINK).next_to(axes.c2p(5.3, 1.7), RIGHT, buff=0.1)

        s2_title = Text("Act 2: Classic JEE Problem Pattern", font_size=24, weight=BOLD, color=YELLOW)
        s2_q = Text(
            "Find distance from A(1, 1) along tan θ = 3/4\nto the line x + y = 7.",
            font_size=19,
            color=WHITE,
            line_spacing=1.2,
        )
        s2_step1 = MathTex(r"\text{Any point on ray: } P = (1 + \tfrac{4}{5}r,\; 1 + \tfrac{3}{5}r)", font_size=24, color=GREEN_C)
        s2_step2 = MathTex(r"\text{Plug into } x + y = 7:", font_size=23, color=PINK)
        s2_step3 = MathTex(r"(1 + \tfrac{4}{5}r) + (1 + \tfrac{3}{5}r) = 7 \implies \tfrac{7}{5}r = 5", font_size=24)
        s2_ans = boxed_formula(
            MathTex(r"r = \frac{25}{7} \approx 3.57 \text{ units (No intersection needed!)}", font_size=23, color=YELLOW),
            color=YELLOW,
        )
        right2 = self.place_right_stack(s2_title, s2_q, s2_step1, s2_step2, s2_step3, s2_ans, buff=0.24)

        self.speak(
            "Now see why JEE loves this form. Suppose you want the distance from 1 comma 1 along slope 3 by 4 "
            "until you hit the pink line x plus y equals 7.",
            Create(target_line),
            FadeIn(target_lbl, s2_title, s2_q, s2_step1),
        )
        self.speak(
            "Instead of solving two equations for the intersection point and then using the distance formula, "
            "just substitute the parametric coordinates of P directly into x plus y equals 7. "
            "One linear equation instantly gives r equals 25 by 7!",
            r_val.animate.set_value(r_hit),
            FadeIn(s2_step2, s2_step3, s2_ans),
            run_time=2.2,
            post_wait=1.0,
        )


# =============================================================================
# MODULE 3 (TYPE 5): PERPENDICULAR DISTANCE, PARALLEL LINES & POSITION OF POINTS
# =============================================================================
class SL_Type5_DistanceAndPosition(NarrationScene):
    def construct(self):
        header = self.build_header(
            "Type 5: Distance Formula & Half-Planes",
            "A Clean Class 10 Proof of Perpendicular Distance + Parallel Lines & Sign Test",
        )
        self.speak(
            "Welcome to Type 5: the perpendicular distance from a point to a line. "
            "Almost everyone memorizes this formula blindly—today we prove it cleanly using a single right triangle.",
            FadeIn(header),
        )

        axes, axis_lbls = self.make_left_axes(
            x_range=(-1.5, 6.0, 1), y_range=(-1.5, 5.0, 1)
        )
        self.play(Create(axes), FadeIn(axis_lbls), run_time=1.0)

        # Line L: 3x + 4y - 12 = 0 -> (0, 3) and (4, 0)
        # Point P(4, 3); vertical drop hits Q(4, 0); foot of perp M(2.56, 1.08)
        pt_P = axes.c2p(4, 3)
        pt_Q = axes.c2p(4, 0)
        pt_M = axes.c2p(2.56, 1.08)

        line_L = Line(axes.c2p(-1.2, 3.9), axes.c2p(5.6, -1.2), color=BLUE_C, stroke_width=3.2)
        lbl_L = MathTex("Ax + By + C = 0", font_size=24, color=BLUE_C).next_to(
            axes.c2p(0.2, 3.2), UP + RIGHT, buff=0.1
        )

        dot_P = Dot(pt_P, color=YELLOW, radius=0.085)
        lbl_P = MathTex("P(x_1, y_1)", font_size=24, color=YELLOW).next_to(dot_P, UP + RIGHT, buff=0.1)

        seg_PM = Line(pt_P, pt_M, color=GREEN_C, stroke_width=3.8)
        dot_M = Dot(pt_M, color=GREEN_C, radius=0.07)
        lbl_M = MathTex("M", font_size=24, color=GREEN_C).next_to(dot_M, DOWN + LEFT, buff=0.1)
        lbl_d = MathTex("d", font_size=26, color=GREEN_C).move_to((pt_P + pt_M) / 2 + UP * 0.25 + LEFT * 0.12)
        rt_M = make_right_angle_mark(pt_M, pt_P, pt_Q, size=0.2, color=GREEN_C)

        seg_PQ = DashedLine(pt_P, pt_Q, color=ORANGE, stroke_width=3.0, dash_length=0.12)
        dot_Q = Dot(pt_Q, color=ORANGE, radius=0.07)
        lbl_Q = MathTex("Q(x_1, y_0)", font_size=22, color=ORANGE).next_to(dot_Q, DOWN + RIGHT, buff=0.1)

        tri_PMQ = Polygon(pt_P, pt_M, pt_Q, fill_color=ORANGE, fill_opacity=0.14, stroke_width=0)

        # Angle alpha at P inside triangle PMQ
        ang_PM = math.atan2(pt_M[1] - pt_P[1], pt_M[0] - pt_P[0])
        ang_PQ = math.atan2(pt_Q[1] - pt_P[1], pt_Q[0] - pt_P[0])
        arc_a = Arc(radius=0.52, start_angle=ang_PM, angle=(ang_PQ - ang_PM), arc_center=pt_P, color=YELLOW)
        mid_a = (ang_PM + ang_PQ) / 2
        txt_a = MathTex(r"\alpha", font_size=24, color=YELLOW).move_to(
            pt_P + np.array([0.78 * math.cos(mid_a), 0.78 * math.sin(mid_a), 0])
        )

        self.speak(
            "Consider a general line A x plus B y plus C equals zero, and a point P outside it. "
            "We want the shortest perpendicular distance d, from P to the foot M.",
            Create(line_L),
            FadeIn(lbl_L, dot_P, lbl_P),
            Create(seg_PM),
            FadeIn(dot_M, lbl_M, lbl_d, rt_M),
        )

        s1_title = Text("Act 1: Proof via Vertical Drop", font_size=24, weight=BOLD, color=YELLOW)
        s1_eq1 = MathTex(r"\text{Vertical drop } Q(x_1, y_0) \text{ lies on } L \implies y_0 = -\frac{Ax_1 + C}{B}", font_size=22, color=ORANGE)
        s1_eq2 = MathTex(r"PQ = |y_1 - y_0| = \frac{|Ax_1 + By_1 + C|}{|B|}", font_size=25, color=ORANGE)
        s1_eq3 = MathTex(r"\text{Slope } |\tan\alpha| = \left|\frac{A}{B}\right| \implies \cos\alpha = \frac{|B|}{\sqrt{A^2 + B^2}}", font_size=23, color=TEAL_C)
        s1_eq4 = MathTex(r"d = PM = PQ \cos\alpha = \frac{|Ax_1 + By_1 + C|}{\sqrt{A^2 + B^2}}", font_size=27, color=GREEN_C)
        s1_box = boxed_formula(s1_eq4, color=GREEN_C)
        right1 = self.place_right_stack(s1_title, s1_eq1, s1_eq2, s1_eq3, s1_box, buff=0.26)

        self.speak(
            "Here is the trick: drop a vertical dashed line straight down from P until it hits the line at Q. "
            "Since P and Q share the same x-coordinate x1, finding y0 from the line equation gives the vertical length P Q instantly.",
            Create(seg_PQ),
            FadeIn(dot_Q, lbl_Q, tri_PMQ, s1_title, s1_eq1, s1_eq2),
        )
        self.speak(
            "Look at the right triangle P M Q. The angle alpha at P equals the acute inclination angle of the line, "
            "so tan alpha is magnitude A over B, which means cos alpha is magnitude B over square root A squared plus B squared.",
            Create(arc_a),
            FadeIn(txt_a, s1_eq3),
        )
        self.speak(
            "Now multiply P Q by cos alpha to get the perpendicular distance d. "
            "Watch magnitude B cancel out cleanly! That leaves the universal distance formula.",
            FadeIn(s1_box),
        )

        # Act 2: Distance between two parallel lines
        self.play(
            FadeOut(dot_P, lbl_P, seg_PM, dot_M, lbl_M, lbl_d, rt_M, seg_PQ, dot_Q, lbl_Q, tri_PMQ, arc_a, txt_a, right1),
            run_time=0.8,
        )

        # Parallel line L2: 3x + 4y - 24 = 0 -> shifted right/up; or 3x + 4y - 2 = 0 (lower)
        # Let's use L1: 3x + 4y - 12 = 0 and L2: 3x + 4y - 22 = 0 (dist = 10/5 = 2)
        line_L2 = Line(axes.c2p(1.0, 4.75), axes.c2p(6.0, 1.0), color=ORANGE, stroke_width=3.2)
        lbl_L1_new = MathTex("L_1: Ax + By + C_1 = 0", font_size=22, color=BLUE_C).move_to(axes.c2p(1.2, 0.7))
        lbl_L2 = MathTex("L_2: Ax + By + C_2 = 0", font_size=22, color=ORANGE).move_to(axes.c2p(3.6, 4.2))
        d_arrow = DoubleArrow(axes.c2p(2.0, 1.5), axes.c2p(3.2, 3.1), buff=0, color=YELLOW, stroke_width=3.2)
        d_txt = MathTex("d", font_size=26, color=YELLOW).next_to(d_arrow, LEFT, buff=0.1)

        s2_title = Text("Act 2: Parallel Lines & Half-Plane Sign Test", font_size=23, weight=BOLD, color=YELLOW)
        s2_par = boxed_formula(
            MathTex(r"d_{\parallel} = \frac{|C_1 - C_2|}{\sqrt{A^2 + B^2}}", font_size=30, color=YELLOW),
            color=YELLOW,
        )
        s2_warn = Text(
            "JEE Trap: Make coefficients A and B IDENTICAL first!\nExample: 3x + 4y = 5 and 6x + 8y = 20 -> divide 2nd by 2.",
            font_size=18,
            color=RED_C,
            line_spacing=1.2,
        )
        s2_half = Text(
            "Position of Two Points Relative to L(x, y) = Ax + By + C:\n• Same sign  => Same side of the line\n• Opposite signs => Opposite sides of the line",
            font_size=18,
            color=GREEN_C,
            line_spacing=1.25,
        )
        right2 = self.place_right_stack(s2_title, s2_par, s2_warn, s2_half, buff=0.28)

        self.speak(
            "If two lines are parallel, pick any point x1, y1 on the first line—so A x1 plus B y1 equals minus C1. "
            "Plugging that into our distance formula gives magnitude C1 minus C2 over root A squared plus B squared. "
            "Always remember to make A and B identical in both equations first!",
            Transform(lbl_L, lbl_L1_new),
            Create(line_L2),
            FadeIn(lbl_L2, d_arrow, d_txt, s2_title, s2_par, s2_warn),
        )

        # Act 3: Half-plane visual sign test on line_L
        self.play(FadeOut(line_L2, lbl_L2, d_arrow, d_txt), run_time=0.6)

        pos_region = Polygon(
            axes.c2p(-1.2, 3.9), axes.c2p(5.6, -1.2), axes.c2p(6.0, 5.0), axes.c2p(-1.5, 5.0),
            fill_color=GREEN_C, fill_opacity=0.14, stroke_width=0
        )
        neg_region = Polygon(
            axes.c2p(-1.2, 3.9), axes.c2p(5.6, -1.2), axes.c2p(-1.5, -1.5),
            fill_color=RED_C, fill_opacity=0.14, stroke_width=0
        )
        p_pos = Dot(axes.c2p(4.0, 3.2), color=GREEN_C, radius=0.09)
        t_pos = MathTex("L > 0", font_size=26, color=GREEN_C).next_to(p_pos, UP, buff=0.12)
        p_neg = Dot(axes.c2p(0.5, 0.5), color=RED_C, radius=0.09)
        t_neg = MathTex("L < 0", font_size=26, color=RED_C).next_to(p_neg, DOWN, buff=0.12)

        self.speak(
            "One last superpower from the numerator A x plus B y plus C! "
            "Every straight line splits the entire 2D plane into two half-planes: "
            "one side where the expression is positive, and the other where it is negative. "
            "Plug in two points: same sign means same side; opposite signs mean opposite sides!",
            FadeIn(pos_region, neg_region, p_pos, t_pos, p_neg, t_neg, s2_half),
            post_wait=1.0,
        )


# =============================================================================
# MODULE 4 (TYPE 6): FAMILY OF STRAIGHT LINES & CONCURRENCY
# =============================================================================
class SL_Type6_FamilyOfLines(NarrationScene):
    def construct(self):
        header = self.build_header(
            "Type 6: Family of Straight Lines (L1 + λ L2 = 0)",
            "The Rotating Pencil of Lines & How to Spot Hidden Fixed Points in JEE",
        )
        self.speak(
            "Welcome to Type 6: the Family of Straight Lines. "
            "This single concept saves minutes in JEE by avoiding messy intersection calculations altogether.",
            FadeIn(header),
        )

        axes, axis_lbls = self.make_left_axes(
            x_range=(-2.0, 6.0, 1), y_range=(-1.5, 6.0, 1)
        )
        self.play(Create(axes), FadeIn(axis_lbls), run_time=1.0)

        # L1: x - y + 1 = 0  (through (2, 3), slope 1)
        # L2: x + y - 5 = 0  (through (2, 3), slope -1)
        # Intersection P(2, 3)
        pt_P = axes.c2p(2, 3)
        line_L1 = Line(axes.c2p(-1.2, -0.2), axes.c2p(4.8, 5.8), color=BLUE_C, stroke_width=3.2)
        line_L2 = Line(axes.c2p(-0.5, 5.5), axes.c2p(5.5, -0.5), color=ORANGE, stroke_width=3.2)
        lbl_L1 = MathTex("L_1 = 0", font_size=24, color=BLUE_C).next_to(axes.c2p(4.3, 5.3), RIGHT, buff=0.1)
        lbl_L2 = MathTex("L_2 = 0", font_size=24, color=ORANGE).next_to(axes.c2p(4.8, 0.2), RIGHT, buff=0.1)

        dot_P = Dot(pt_P, color=YELLOW, radius=0.095)
        lbl_P = MathTex("P(x_0, y_0)", font_size=24, color=YELLOW).next_to(dot_P, UP, buff=0.22)

        self.speak(
            "Suppose two fixed lines L1 equals zero and L2 equals zero intersect at a point P with coordinates x0, y0.",
            Create(line_L1),
            Create(line_L2),
            FadeIn(lbl_L1, lbl_L2, dot_P, lbl_P),
        )

        # Act 1: 2-line proof of L1 + lambda L2 = 0
        s1_title = Text("Act 1: The Two-Line Proof", font_size=24, weight=BOLD, color=YELLOW)
        s1_eq1 = MathTex(r"\text{Combine them: } L_1 + \lambda L_2 = 0 \quad (\lambda \in \mathbb{R})", font_size=25, color=GREEN_C)
        s1_eq2 = Text("1. It is still degree 1 in x and y => ALWAYS a straight line!", font_size=19, color=WHITE)
        s1_eq3 = MathTex(r"\text{2. Plug in } P(x_0, y_0): \; \underbrace{L_1(x_0, y_0)}_{= 0} + \lambda \underbrace{L_2(x_0, y_0)}_{= 0} = 0", font_size=23, color=YELLOW)
        s1_box = boxed_formula(
            Text("Every value of λ gives a NEW line locked to P!", font_size=20, color=GREEN_C),
            color=GREEN_C,
        )
        right1 = self.place_right_stack(s1_title, s1_eq1, s1_eq2, s1_eq3, s1_box, buff=0.28)

        self.speak(
            "Now build a new equation: L1 plus lambda times L2 equals zero, where lambda is any real number. "
            "First, since x and y only appear to power one, this is guaranteed to be a straight line.",
            FadeIn(s1_title, s1_eq1, s1_eq2),
        )
        self.speak(
            "Second, plug in the intersection point P. Because P lies on both lines, L1 is zero and L2 is zero. "
            "Zero plus lambda times zero is ALWAYS zero, no matter what lambda you choose!",
            Write(s1_eq3),
            FadeIn(s1_box),
        )

        # Act 2: Live rotating fan of lines via ValueTracker
        lam_tracker = ValueTracker(-2.5)

        def make_family_line(lam_val, color=GREEN_C, stroke_width=3.2, opacity=1.0):
            # Normal vector to (1+lam)x + (lam-1)y + (1-5*lam) = 0 is (1+lam, lam-1)
            # Direction vector in math coords is (1-lam, 1+lam)
            dx = 1.0 - lam_val
            dy = 1.0 + lam_val
            norm = math.hypot(dx, dy)
            if norm < 1e-6:
                dx, dy = 1.0, 0.0
            else:
                dx, dy = dx / norm, dy / norm
            p1 = axes.c2p(2.0 - 3.6 * dx, 3.0 - 3.6 * dy)
            p2 = axes.c2p(2.0 + 3.6 * dx, 3.0 + 3.6 * dy)
            return Line(p1, p2, color=color, stroke_width=stroke_width, stroke_opacity=opacity)

        live_line = always_redraw(lambda: make_family_line(lam_tracker.get_value(), color=GREEN_C, stroke_width=3.6))
        lam_label = always_redraw(
            lambda: VGroup(
                MathTex(r"\lambda =", font_size=28, color=GREEN_C),
                DecimalNumber(lam_tracker.get_value(), num_decimal_places=2, include_sign=True, font_size=28, color=GREEN_C),
            ).arrange(RIGHT, buff=0.12).move_to(axes.c2p(0.0, 5.3))
        )

        ghost_lines = VGroup(
            *[
                make_family_line(lv, color=TEAL_C, stroke_width=1.5, opacity=0.35)
                for lv in [-2.0, -0.6, 0.35, 1.0, 2.2]
            ]
        )

        self.play(Create(live_line), FadeIn(lam_label), run_time=0.7)
        self.speak(
            "Watch the green line spin like a radar needle as lambda changes from minus 2.5 to plus 3! "
            "No matter how fast it rotates, it stays pinned to the exact intersection point P. "
            "This entire fan of lines is called a pencil of concurrent lines.",
            lam_tracker.animate.set_value(3.0),
            FadeIn(ghost_lines),
            run_time=3.6,
        )

        # Act 3: JEE Reverse Trick (Spotting the hidden fixed point)
        self.play(FadeOut(right1), run_time=0.6)

        s2_title = Text("Act 2: The JEE Reverse Trick!", font_size=25, weight=BOLD, color=YELLOW)
        s2_q = Text("Find the fixed point through which this line ALWAYS passes:", font_size=19, color=WHITE)
        s2_eq1 = MathTex(r"(1 + 2k)x + (1 - k)y - 3(1 + k) = 0", font_size=25, color=ORANGE)
        s2_step = Text("Group terms WITHOUT k, and terms WITH k:", font_size=19, color=BLUE_C)
        s2_eq2 = MathTex(r"\underbrace{(x + y - 3)}_{L_1} + k\underbrace{(2x - y - 3)}_{L_2} = 0", font_size=26, color=GREEN_C)
        s2_ans = boxed_formula(
            MathTex(r"\text{Solve } L_1 = 0, L_2 = 0 \implies \text{Fixed Point } (2, 1)", font_size=24, color=YELLOW),
            color=YELLOW,
        )
        s2_note = Text(
            "Concurrency Test: 3 lines L1, L2, L3 are concurrent iff\nL3 belongs to the family L1 + λ L2 = 0 (determinant = 0).",
            font_size=18,
            color=GREY_A,
            line_spacing=1.2,
        )
        right2 = self.place_right_stack(s2_title, s2_q, s2_eq1, s2_step, s2_eq2, s2_ans, s2_note, buff=0.22)

        self.speak(
            "In JEE, you often see this in reverse: a line equation containing an unknown parameter k. "
            "Simply separate the terms without k and the terms with k into L1 plus k times L2 equals zero.",
            FadeIn(s2_title, s2_q, s2_eq1, s2_step, s2_eq2),
        )
        self.speak(
            "Solve L1 equals zero and L2 equals zero—here, 2 comma 1—and you instantly uncover the hidden fixed point! "
            "And three lines are concurrent if and only if the third line belongs to the family of the first two.",
            FadeIn(s2_ans, s2_note),
            post_wait=1.0,
        )


# =============================================================================
# MODULE 5 (TYPE 7): ANGLE BISECTORS & ACUTE / OBTUSE TEST
# =============================================================================
class SL_Type7_AngleBisectors(NarrationScene):
    def construct(self):
        header = self.build_header(
            "Type 7: Angle Bisectors & Acute/Obtuse Test",
            "Equidistant Locus Proof, Perpendicularity & the JEE Sign Rule",
        )
        self.speak(
            "Welcome to Type 7: Angle Bisectors of two intersecting lines. "
            "Once again, a single Class 9 geometry fact unlocks the entire JEE derivation.",
            FadeIn(header),
        )

        axes, axis_lbls = self.make_left_axes(
            x_range=(-2.5, 5.5, 1), y_range=(-1.5, 6.0, 1)
        )
        self.play(Create(axes), FadeIn(axis_lbls), run_time=1.0)

        # L1: 3x - 4y + 6 = 0  (C1 = +6 > 0, norm = 5)
        # L2: -12x - 5y + 39 = 0 (C2 = +39 > 0, norm = 13)
        # Intersection: I(2, 3)
        # Acute bisector (+): 11x - 3y - 13 = 0 (slope 11/3, passes through (2, 3))
        # Obtuse bisector (-): 3x + 11y - 39 = 0 (slope -3/11, passes through (2, 3))
        line_L1 = Line(axes.c2p(-2.0, 0.0), axes.c2p(5.2, 5.4), color=BLUE_C, stroke_width=3.2)
        line_L2 = Line(axes.c2p(0.8, 5.88), axes.c2p(3.8, -1.32), color=ORANGE, stroke_width=3.2)
        lbl_L1 = MathTex("L_1", font_size=24, color=BLUE_C).next_to(axes.c2p(4.7, 5.0), DOWN + RIGHT, buff=0.08)
        lbl_L2 = MathTex("L_2", font_size=24, color=ORANGE).next_to(axes.c2p(3.6, -0.8), RIGHT, buff=0.1)

        pt_I = axes.c2p(2, 3)
        dot_I = Dot(pt_I, color=WHITE, radius=0.075)

        # Bisectors
        b_acute = Line(axes.c2p(0.85, -1.216), axes.c2p(2.75, 5.75), color=GREEN_C, stroke_width=3.2)
        b_obtuse = Line(axes.c2p(-2.2, 4.145), axes.c2p(5.3, 2.1), color=RED_C, stroke_width=2.8)
        lbl_ba = Text("Acute Bisector", font_size=16, color=GREEN_C).next_to(axes.c2p(2.6, 5.4), LEFT, buff=0.1)
        lbl_bo = Text("Obtuse Bisector", font_size=16, color=RED_C).next_to(axes.c2p(-1.2, 4.1), UP, buff=0.12)

        self.speak(
            "Take two intersecting lines L1 and L2. Notice they form two pairs of vertically opposite angles: "
            "an acute pair, and an obtuse pair. That means there are ALWAYS two angle bisectors.",
            Create(line_L1),
            Create(line_L2),
            FadeIn(lbl_L1, lbl_L2, dot_I),
        )

        # Moving point P along acute bisector dropping perpendiculars to L1 & L2
        t_val = ValueTracker(-1.8)

        def get_math_P():
            t = t_val.get_value()
            # Unit vector along acute bisector 11x - 3y - 13 = 0 is (3, 11)/sqrt(130)
            ux, uy = 3.0 / math.sqrt(130), 11.0 / math.sqrt(130)
            return 2.0 + t * ux, 3.0 + t * uy

        def foot_on_line(px, py, A, B, C):
            k = (A * px + B * py + C) / (A * A + B * B)
            return px - A * k, py - B * k

        def build_live_equidistant():
            px, py = get_math_P()
            f1x, f1y = foot_on_line(px, py, 3, -4, 6)
            f2x, f2y = foot_on_line(px, py, -12, -5, 39)
            p_sc = axes.c2p(px, py)
            f1_sc = axes.c2p(f1x, f1y)
            f2_sc = axes.c2p(f2x, f2y)
            d1 = abs(3 * px - 4 * py + 6) / 5.0
            d2 = abs(-12 * px - 5 * py + 39) / 13.0

            grp = VGroup(
                DashedLine(p_sc, f1_sc, color=YELLOW, stroke_width=2.6, dash_length=0.09),
                DashedLine(p_sc, f2_sc, color=YELLOW, stroke_width=2.6, dash_length=0.09),
                Dot(f1_sc, color=BLUE_C, radius=0.06),
                Dot(f2_sc, color=ORANGE, radius=0.06),
                Dot(p_sc, color=YELLOW, radius=0.085),
                MathTex(f"d_1 = {d1:.2f} = d_2", font_size=24, color=YELLOW).move_to(axes.c2p(0.2, 5.45)),
            )
            return grp

        live_eq = always_redraw(build_live_equidistant)

        s1_title = Text("Act 1: Proof from Equidistant Locus", font_size=24, weight=BOLD, color=YELLOW)
        s1_t1 = Text("Any point P(x, y) on a bisector has equal distances to L1 and L2:", font_size=19, color=WHITE)
        s1_eq1 = MathTex(r"d_1 = d_2 \implies \frac{|A_1 x + B_1 y + C_1|}{\sqrt{A_1^2 + B_1^2}} = \frac{|A_2 x + B_2 y + C_2|}{\sqrt{A_2^2 + B_2^2}}", font_size=22, color=YELLOW)
        s1_eq2 = boxed_formula(
            MathTex(r"\frac{A_1 x + B_1 y + C_1}{\sqrt{A_1^2 + B_1^2}} = \pm \frac{A_2 x + B_2 y + C_2}{\sqrt{A_2^2 + B_2^2}}", font_size=24, color=GREEN_C),
            color=GREEN_C,
        )
        s1_perp = MathTex(r"\text{Always Perpendicular: } 2\alpha + 2\beta = 180^\circ \implies \alpha + \beta = 90^\circ", font_size=22, color=BLUE_C)
        right1 = self.place_right_stack(s1_title, s1_t1, s1_eq1, s1_eq2, s1_perp, buff=0.26)

        self.speak(
            "In Class 9, you proved that every point on an angle bisector is equally distant from both arms of the angle. "
            "Watch the yellow point glide along the green bisector: its perpendicular distances d1 and d2 stay perfectly equal!",
            Create(b_acute),
            FadeIn(lbl_ba, live_eq, s1_title, s1_t1, s1_eq1),
        )
        self.play(t_val.animate.set_value(2.2), run_time=2.2)

        self.speak(
            "Remove the modulus signs to get the plus-or-minus formula—giving both the green and red bisectors. "
            "And notice: since two adjacent angles add to 180 degrees, their halves always add to 90 degrees. "
            "So the two angle bisectors are ALWAYS perpendicular!",
            Create(b_obtuse),
            FadeIn(lbl_bo, s1_eq2, s1_perp),
        )

        # Act 2: JEE Acute vs Obtuse Bisector Identification Rule
        self.play(FadeOut(live_eq, right1), run_time=0.6)

        dot_origin = Dot(axes.c2p(0, 0), color=YELLOW, radius=0.09)
        lbl_origin = MathTex("O(0, 0)", font_size=22, color=YELLOW).next_to(dot_origin, DOWN + LEFT, buff=0.1)

        s2_title = Text("Act 2: Which Sign (+ or -) is ACUTE?", font_size=24, weight=BOLD, color=YELLOW)
        s2_step1 = Text("Step 1: Rewrite both lines so C1 > 0 and C2 > 0.", font_size=19, color=WHITE)
        s2_step2 = Text("  -> Then (+) ALWAYS gives the bisector containing Origin (0,0).", font_size=18, color=BLUE_C)
        s2_step3 = MathTex(r"\text{Step 2: Check the sign of } (A_1 A_2 + B_1 B_2):", font_size=24, color=ORANGE)
        s2_case1 = Text("• If A1 A2 + B1 B2 > 0  =>  (+) is OBTUSE,  (-) is ACUTE", font_size=18, color=RED_C)
        s2_case2 = Text("• If A1 A2 + B1 B2 < 0  =>  (+) is ACUTE,   (-) is OBTUSE", font_size=18, color=GREEN_C)
        s2_verify = boxed_formula(
            Text("Universal Safety Check: Find angle φ between bisector & L1.\nIf tan φ < 1 (φ < 45°), it MUST be the acute bisector!", font_size=17, color=YELLOW, line_spacing=1.2),
            color=YELLOW,
        )
        right2 = self.place_right_stack(
            s2_title, s2_step1, s2_step2, s2_step3, s2_case1, s2_case2, s2_verify, buff=0.20
        )

        self.speak(
            "Now for the favorite JEE question: how do you know whether the plus sign gives the acute or obtuse bisector? "
            "Step one: make both constant terms C1 and C2 positive. Then the plus sign always gives the bisector containing the origin.",
            FadeIn(dot_origin, lbl_origin, s2_title, s2_step1, s2_step2),
        )
        self.speak(
            "Step two: compute A1 A2 plus B1 B2. If it is positive, the plus sign is obtuse and the minus sign is acute. "
            "If it is negative, the plus sign is acute!",
            FadeIn(s2_step3, s2_case1, s2_case2),
        )
        self.speak(
            "And if you ever forget the sign rule in the exam hall, use pure logic: "
            "an acute angle is less than 90 degrees, so half of it is less than 45 degrees. "
            "Just check if tan of the angle between your bisector and L1 is less than one!",
            FadeIn(s2_verify),
            post_wait=1.0,
        )


# =============================================================================
# MODULE 6 (TYPE 8): PAIR OF STRAIGHT LINES & HOMOGENIZATION
# =============================================================================
class SL_Type8_PairOfLines(NarrationScene):
    def construct(self):
        header = self.build_header(
            "Type 8: Pair of Straight Lines & Homogenization",
            "Two Lines Hidden Inside One Quadratic + JEE Advanced Homogenization",
        )
        self.speak(
            "Welcome to Type 8, the grand finale of Straight Lines: Pair of Straight Lines and Homogenization. "
            "This looks advanced, yet it starts with simple Class 9 algebraic factoring!",
            FadeIn(header),
        )

        axes, axis_lbls = self.make_left_axes(
            x_range=(-3.5, 3.5, 1), y_range=(-3.5, 3.5, 1)
        )
        self.play(Create(axes), FadeIn(axis_lbls), run_time=1.0)

        # Pair of lines through origin: y = 2x (m1=2) and y = 0.5x (m2=0.5)
        # Combined: (y - 2x)(2y - x) = 0 => 2x^2 - 5xy + 2y^2 = 0
        line_m1 = Line(axes.c2p(-1.6, -3.2), axes.c2p(1.6, 3.2), color=BLUE_C, stroke_width=3.2)
        line_m2 = Line(axes.c2p(-3.2, -1.6), axes.c2p(3.2, 1.6), color=ORANGE, stroke_width=3.2)
        lbl_m1 = MathTex("y = m_1 x", font_size=24, color=BLUE_C).next_to(axes.c2p(1.5, 3.0), RIGHT, buff=0.1)
        lbl_m2 = MathTex("y = m_2 x", font_size=24, color=ORANGE).next_to(axes.c2p(2.7, 1.35), DOWN, buff=0.14)
        dot_O = Dot(axes.c2p(0, 0), color=YELLOW, radius=0.08)

        s1_title = Text("Act 1: Multiplying Two Lines Together", font_size=24, weight=BOLD, color=YELLOW)
        s1_eq1 = MathTex(r"(y - m_1 x)(y - m_2 x) = 0", font_size=26, color=WHITE)
        s1_eq2 = MathTex(r"\text{General form: } ax^2 + 2hxy + by^2 = 0", font_size=27, color=YELLOW)
        s1_eq3 = MathTex(r"\text{Divide by } x^2 \; (m = \tfrac{y}{x}): \; bm^2 + 2hm + a = 0", font_size=25, color=BLUE_C)
        s1_vieta = boxed_formula(
            MathTex(r"m_1 + m_2 = -\frac{2h}{b}, \qquad m_1 m_2 = \frac{a}{b}", font_size=28, color=GREEN_C),
            color=GREEN_C,
        )
        right1 = self.place_right_stack(s1_title, s1_eq1, s1_eq2, s1_eq3, s1_vieta, buff=0.28)

        self.speak(
            "Take two lines passing through the origin: y equals m1 x and y equals m2 x. "
            "If you multiply their equations together, every term has total degree two: a x squared plus 2 h x y plus b y squared equals zero.",
            Create(line_m1),
            Create(line_m2),
            FadeIn(lbl_m1, lbl_m2, dot_O, s1_title, s1_eq1, s1_eq2),
        )
        self.speak(
            "Divide the whole equation by x squared and put m equals y by x. "
            "You get a simple Class 10 quadratic in slope m! "
            "So without ever factoring, the sum of slopes is minus 2h over b, and the product of slopes is a over b.",
            Write(s1_eq3),
            FadeIn(s1_vieta),
        )

        # Act 2: Angle formula & Dynamic visual of the 3 special conditions
        self.play(FadeOut(right1, line_m1, line_m2, lbl_m1, lbl_m2), run_time=0.7)

        # Dynamic symmetric pair around 45 deg: angles (45° - delta) and (45° + delta)
        delta_t = ValueTracker(0.32)  # radians (~18.3 deg half-angle => 36.7 deg between lines)

        def make_pair_line(sign, color):
            ang = PI / 4 + sign * delta_t.get_value()
            dx, dy = 3.1 * math.cos(ang), 3.1 * math.sin(ang)
            return Line(axes.c2p(-dx, -dy), axes.c2p(dx, dy), color=color, stroke_width=3.4)

        dyn_l1 = always_redraw(lambda: make_pair_line(+1, BLUE_C))
        dyn_l2 = always_redraw(lambda: make_pair_line(-1, ORANGE))
        status_badge = always_redraw(
            lambda: Text(
                "Perpendicular! (a + b = 0)"
                if abs(delta_t.get_value() - PI / 4) < 0.04
                else ("Coincident! (h² = ab)" if abs(delta_t.get_value()) < 0.04 else "Distinct Real Lines (h² > ab)"),
                font_size=20,
                weight=BOLD,
                color=GREEN_C if abs(delta_t.get_value() - PI / 4) < 0.04 else (RED_C if abs(delta_t.get_value()) < 0.04 else YELLOW),
            ).move_to(axes.c2p(0, 3.15))
        )

        s2_title = Text("Act 2: Angle Formula & 3 Golden Conditions", font_size=23, weight=BOLD, color=YELLOW)
        s2_eq1 = MathTex(r"|m_1 - m_2| = \sqrt{(m_1+m_2)^2 - 4m_1 m_2} = \frac{2\sqrt{h^2 - ab}}{|b|}", font_size=22)
        s2_eq2 = boxed_formula(
            MathTex(r"\tan\theta = \frac{2\sqrt{h^2 - ab}}{|a + b|}", font_size=32, color=GREEN_C),
            color=GREEN_C,
        )
        s2_c1 = Text("1. Real & Distinct Lines  <=>  h² - ab > 0", font_size=19, color=YELLOW)
        s2_c2 = Text("2. Coincident (Merged)   <=>  h² - ab = 0", font_size=19, color=RED_C)
        s2_c3 = Text("3. Perpendicular (90°)   <=>  a + b = 0  (coeff x² + coeff y² = 0)", font_size=19, color=GREEN_C)
        right2 = self.place_right_stack(s2_title, s2_eq1, s2_eq2, s2_c1, s2_c2, s2_c3, buff=0.25)

        self.speak(
            "Plug m1 plus m2 and m1 m2 into our Type 3 angle formula, and you get tan theta equals 2 root h squared minus a b, over magnitude a plus b. "
            "Every single condition in JEE drops straight out of this formula!",
            Create(dyn_l1),
            Create(dyn_l2),
            FadeIn(status_badge, s2_title, s2_eq1, s2_eq2, s2_c1),
        )
        self.speak(
            "When h squared equals a b, the numerator becomes zero—the two lines close together and merge into one coincident line!",
            delta_t.animate.set_value(0.0),
            FadeIn(s2_c2),
            run_time=1.8,
        )
        self.speak(
            "And when a plus b equals zero, the denominator becomes zero so tan theta shoots to infinity—the two lines snap open to ninety degrees! "
            "Memorize that shortcut: perpendicular pair means coefficient of x squared plus coefficient of y squared equals zero.",
            delta_t.animate.set_value(PI / 4),
            FadeIn(s2_c3),
            run_time=2.0,
        )

        # Act 3: JEE Advanced Crown Jewel — Homogenization Visual Intuition
        self.play(FadeOut(dyn_l1, dyn_l2, status_badge, right2), run_time=0.8)

        # Circle x^2 + y^2 = 4 (radius 2) cut by line x + y = 2 -> hits A(2, 0) and B(0, 2)
        circle = ParametricFunction(
            lambda t: axes.c2p(2 * math.cos(t), 2 * math.sin(t)),
            t_range=[0, TAU],
            color=BLUE_C,
            stroke_width=3.0,
        )
        chord_line = Line(axes.c2p(-0.8, 2.8), axes.c2p(2.8, -0.8), color=ORANGE, stroke_width=3.0)
        lbl_curve = MathTex("x^2 + y^2 = 4", font_size=22, color=BLUE_C).move_to(axes.c2p(-2.2, -2.5))
        lbl_chord = MathTex("lx + my = 1", font_size=22, color=ORANGE).next_to(axes.c2p(2.2, -0.2), RIGHT, buff=0.08)

        pt_A = axes.c2p(2, 0)
        pt_B = axes.c2p(0, 2)
        dot_A = Dot(pt_A, color=YELLOW, radius=0.085)
        dot_B = Dot(pt_B, color=YELLOW, radius=0.085)
        lbl_A = MathTex("A", font_size=24, color=YELLOW).next_to(dot_A, DOWN + RIGHT, buff=0.08)
        lbl_B = MathTex("B", font_size=24, color=YELLOW).next_to(dot_B, UP + LEFT, buff=0.08)

        ray_OA = Line(axes.c2p(-0.5, 0), axes.c2p(3.0, 0), color=GREEN_C, stroke_width=3.6)
        ray_OB = Line(axes.c2p(0, -0.5), axes.c2p(0, 3.0), color=GREEN_C, stroke_width=3.6)
        rt_O = make_right_angle_mark(axes.c2p(0, 0), pt_A, pt_B, size=0.28, color=GREEN_C)

        s3_title = Text("Act 3: JEE Advanced Weapon — Homogenization", font_size=22, weight=BOLD, color=YELLOW)
        s3_t1 = Text("A line cuts a curve at A & B. Find the pair of lines OA & OB:", font_size=18, color=WHITE)
        s3_eq1 = MathTex(r"\text{Curve: } x^2 + y^2 = 4, \qquad \text{Line: } \frac{x + y}{2} = 1", font_size=23, color=BLUE_C)
        s3_eq2 = MathTex(r"\text{Multiply degree-0 term by } (1)^2 = \left(\frac{x+y}{2}\right)^2:", font_size=21, color=ORANGE)
        s3_eq3 = MathTex(r"x^2 + y^2 = 4\left(\frac{x+y}{2}\right)^2 \implies xy = 0", font_size=26, color=GREEN_C)
        s3_box = boxed_formula(
            Text("Now EVERY term is degree 2 => Exact pair OA & OB!\nCheck a + b = 0 + 0 = 0 => ∠AOB = 90° instantly!", font_size=18, color=YELLOW, line_spacing=1.2),
            color=YELLOW,
        )
        right3 = self.place_right_stack(s3_title, s3_t1, s3_eq1, s3_eq2, s3_eq3, s3_box, buff=0.23)

        self.speak(
            "Finally, meet Homogenization—a favorite JEE Advanced trick. "
            "Suppose a line cuts a circle or parabola at two points A and B, and you want the pair of lines O A and O B joining them to the origin.",
            Create(circle),
            Create(chord_line),
            FadeIn(lbl_curve, lbl_chord, dot_A, dot_B, lbl_A, lbl_B, s3_title, s3_t1, s3_eq1),
        )
        self.speak(
            "Rewrite the line as something equal to 1, and multiply the lower-degree terms of the curve by powers of 1 "
            "until every single term has degree two! "
            "The resulting homogeneous equation automatically passes through O, A, and B—giving the exact pair O A and O B without ever finding A or B!",
            Write(s3_eq2),
            Write(s3_eq3),
            Create(ray_OA),
            Create(ray_OB),
            FadeIn(rt_O, s3_box),
            post_wait=1.2,
        )


# =============================================================================
# SEQUENTIAL GITHUB ACTIONS RUNNER
# =============================================================================
SCENES = [
    "SL_Type3_AngleBetweenLines",
    "SL_Type4_ParametricForm",
    "SL_Type5_DistanceAndPosition",
    "SL_Type6_FamilyOfLines",
    "SL_Type7_AngleBisectors",
    "SL_Type8_PairOfLines",
]


def main():
    os.makedirs(FINAL_VIDEO_DIR, exist_ok=True)
    script_path = os.path.abspath(__file__)

    for idx, scene_name in enumerate(SCENES, start=1):
        print(f"\n{'=' * 65}", flush=True)
        print(f"[{idx}/{len(SCENES)}] Rendering {scene_name}...", flush=True)
        print(f"{'=' * 65}", flush=True)

        cmd = [
            sys.executable,
            "-m",
            "manim",
            "-qm",
            "--disable_caching",
            script_path,
            scene_name,
        ]
        subprocess.run(cmd, check=True)

        matches = glob.glob(f"media/videos/**/{scene_name}.mp4", recursive=True)
        if not matches:
            raise FileNotFoundError(f"Rendered MP4 not found for {scene_name}")

        src_mp4 = matches[0]
        dst_mp4 = os.path.join(FINAL_VIDEO_DIR, f"{idx:02d}_{scene_name}.mp4")
        shutil.copy2(src_mp4, dst_mp4)
        print(f"[OK] Saved -> {dst_mp4}", flush=True)

        # Free partial movie cache after each scene to keep GitHub runner memory/disk lean
        partial_dirs = glob.glob("media/videos/**/partial_movie_files", recursive=True)
        for pdir in partial_dirs:
            shutil.rmtree(pdir, ignore_errors=True)

    print("\nAll 6 Straight Lines visual proof videos rendered successfully!", flush=True)


if __name__ == "__main__":
    main()
