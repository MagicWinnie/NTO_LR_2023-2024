# -*- coding: utf-8 -*-
import os
import glob
import shutil

FIGURE_SIZE = 0.5  # метры
FIGURES_DIR = "figures"
MODELS_DIR = "models"
files = glob.glob(os.path.join(FIGURES_DIR, "*.png"))

for file in files:
    name = file.split("/")[-1].replace(".png", "")

    model_dir = os.path.join(MODELS_DIR, name)
    scripts_dir = os.path.join(model_dir, "materials", "scripts")
    textures_dir = os.path.join(model_dir, "materials", "textures")

    # Создадим директории в соответствующей структуре:
    # model
    # ├── materials
    # │   ├── scripts
    # │   │   └── model.material
    # │   └── textures
    # │       └── model.png
    # ├── model.config
    # └── model.sdf
    os.makedirs(scripts_dir, exist_ok=True)
    os.makedirs(textures_dir, exist_ok=True)

    # Скопируем текстуру
    shutil.copy(file, textures_dir)

    # Создадим скрипт для материала
    with open(os.path.join(scripts_dir, "model.material"), "w") as fp:
        fp.write(
            """material nto_flying_goat/{}
{{
    technique
    {{
        pass
        {{
            alpha_rejection greater 128
            texture_unit
            {{
                texture {}.png
                filtering none
                scale 1.0 1.0
            }}
        }}
    }}
}}""".format(
                name, name
            )
        )

    # Создадим файл модели
    with open(os.path.join(model_dir, "model.sdf"), "w") as fp:
        fp.write(
            """<?xml version="1.0"?>
<sdf version="1.5">
    <model name="nto_flying_goat_{}">
        <static>true</static>
        <link name="nto_flying_goat_{}_link">
            <pose>0 0 1e-3 0 0 0</pose>
            <visual name="visual_nto_flying_goat_{}">
                <cast_shadows>false</cast_shadows>
                <geometry>
                    <box>
                        <size>{} {} 1e-3</size>
                    </box>
                </geometry>
                <material>
                    <script>
                        <uri>model://{}/materials/scripts</uri>
                        <uri>model://{}/materials/textures</uri>
                        <name>nto_flying_goat/{}</name>
                    </script>
                </material>
            </visual>
        </link>
    </model>
</sdf>""".format(
                name, name, name, FIGURE_SIZE, FIGURE_SIZE, name, name, name
            )
        )

    # Создадим конфиг файл модели
    with open(os.path.join(model_dir, "model.config"), "w") as fp:
        fp.write(
            """<?xml version="1.0"?>
<model>
    <name>{}</name>
    <version>1.0</version>
    <sdf version="1.5">model.sdf</sdf>
    <author>
        <name>Dmitriy Okoneshnikov</name>
        <email>magicwinnie@yandex.ru</email>
    </author>
</model>""".format(
                name.replace("_", " ").title()
            )
        )
