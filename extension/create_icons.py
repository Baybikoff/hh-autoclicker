#!/usr/bin/env python3
"""Создать иконки 16x16, 48x48, 128x128 для расширения. Требуется: pip install Pillow"""
from PIL import Image

def create_icon(size):
    img = Image.new('RGBA', (size, size), (66, 133, 244, 255))  # синий цвет
    # белая буква H в центре (упрощённо — прямоугольник)
    margin = size // 4
    for y in range(margin, size - margin):
        for x in range(size // 2 - 2, size // 2 + 2):
            if 0 <= x < size:
                img.putpixel((x, y), (255, 255, 255, 255))
    return img

for s in [16, 48, 128]:
    create_icon(s).save(f'icons/icon{s}.png')
print('Icons created: icons/icon16.png, icon48.png, icon128.png')
