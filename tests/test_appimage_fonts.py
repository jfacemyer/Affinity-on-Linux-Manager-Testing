"""An AppImage's own Wine's fonts are not another Wine's (queue I5)."""

from affinity_manager import regfile

MOUNTED = r"Z:\tmp\.mount_AffiniCObgkb\usr\share\wine\fonts\marlett.ttf"


def test_the_mounted_images_fonts_belong_to_an_appimage_install(tmp_path):
    (tmp_path / ".affinity-appimage.json").write_text("{}")
    assert not regfile.is_other_wines_font(MOUNTED, tmp_path)
    assert regfile.is_other_wines_font(r"Z:\usr\share\wine\fonts\msyh.ttf", tmp_path)


def test_in_any_other_prefix_they_are_foreign(tmp_path):
    assert regfile.is_other_wines_font(MOUNTED, tmp_path)
