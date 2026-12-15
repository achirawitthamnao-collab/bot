# Image rendering helpers for saved Discord role profiles.
import io
import os
import discord
from PIL import Image, ImageDraw, ImageFont, ImageOps

def _profile_font(size: int, bold: bool = False):
    font_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in font_paths:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _profile_text(value, limit: int = 70) -> str:
    text = str(value or "").replace("\n", " ").strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _render_role_profile_images(
    guild: discord.Guild,
    role: discord.Role,
    profiles: list[dict],
    avatar_data: dict[int, bytes] | None = None,
) -> list[io.BytesIO]:
    width = 1500
    row_height = 142
    header_height = 145
    per_image = 8
    title_font = _profile_font(42, bold=True)
    subtitle_font = _profile_font(24)
    name_font = _profile_font(28, bold=True)
    detail_font = _profile_font(21)
    images = []
    avatar_data = avatar_data or {}
    avatar_size = 88

    pages = max(1, (len(profiles) + per_image - 1) // per_image)
    for page_index in range(pages):
        page_profiles = profiles[page_index * per_image : (page_index + 1) * per_image]
        height = header_height + max(1, len(page_profiles)) * row_height + 35
        image = Image.new("RGB", (width, height), "#101827")
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle(
            (22, 22, width - 22, height - 22), radius=24, fill="#17243a"
        )
        draw.text((58, 48), f"Role: {role.name}", font=title_font, fill="#f8fafc")
        draw.text(
            (60, 98),
            f"{guild.name}  •  {len(profiles)} members  •  page {page_index + 1}/{pages}",
            font=subtitle_font,
            fill="#93c5fd",
        )

        if not page_profiles:
            draw.text(
                (60, header_height + 40),
                "No members have this role.",
                font=detail_font,
                fill="#cbd5e1",
            )

        for row_index, profile in enumerate(page_profiles):
            top = header_height + row_index * row_height
            fill = "#20314d" if row_index % 2 == 0 else "#1b2a43"
            draw.rounded_rectangle(
                (48, top, width - 48, top + row_height - 12),
                radius=16,
                fill=fill,
            )
            avatar_bytes = avatar_data.get(profile["id"])
            if avatar_bytes:
                try:
                    avatar = Image.open(io.BytesIO(avatar_bytes))
                    if getattr(avatar, "is_animated", False):
                        avatar.seek(0)
                    avatar = ImageOps.fit(
                        avatar.convert("RGBA"),
                        (avatar_size, avatar_size),
                        method=Image.Resampling.LANCZOS,
                    )
                    mask = Image.new("L", (avatar_size, avatar_size), 0)
                    ImageDraw.Draw(mask).ellipse(
                        (0, 0, avatar_size - 1, avatar_size - 1), fill=255
                    )
                    image.paste(
                        avatar,
                        (68, top + 19),
                        mask,
                    )
                except (OSError, ValueError):
                    draw.ellipse(
                        (68, top + 19, 68 + avatar_size, top + 19 + avatar_size),
                        fill="#334155",
                    )

            name = _profile_text(profile["display_name"], 42)
            character = _profile_text(profile["character_name"], 42)
            description = _profile_text(profile["description"], 78)
            draw.text((178, top + 18), name, font=name_font, fill="#ffffff")
            draw.text(
                (178, top + 57),
                f"@{_profile_text(profile['username'], 42)}  |  ID: {profile['id']}",
                font=detail_font,
                fill="#bfdbfe",
            )
            extra = f"Character: {character}" if character else "Character: -"
            if description:
                extra += f"  |  {description}"
            draw.text(
                (178, top + 91),
                _profile_text(extra, 95),
                font=detail_font,
                fill="#cbd5e1",
            )

        output = io.BytesIO()
        image.save(output, format="PNG", optimize=True)
        output.seek(0)
        images.append(output)
    return images

