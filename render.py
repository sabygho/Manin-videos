import os

scene_code = """
from manim import *

class DemoScene(Scene):
    def construct(self):
        circle = Circle(color=BLUE, fill_opacity=0.5)
        square = Square(color=GREEN, fill_opacity=0.5)
        text = Text("GitHub Actions Works!", font_size=36).to_edge(UP)

        self.play(Write(text))
        self.play(Create(circle))
        self.play(Transform(circle, square))
        self.wait(1)
"""

with open("scene.py", "w", encoding="utf-8") as f:
    f.write(scene_code)

os.system("manim -ql scene.py DemoScene")
