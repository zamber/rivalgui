import unittest
from PIL import Image
from rivalgui import canvas


class CanvasTest(unittest.TestCase):
    def test_blank_is_all_zero(self):
        self.assertEqual(canvas.encode_image(canvas.blank_image()), bytes(canvas.SIZE))

    def test_page_major_lsb_mapping(self):
        img = Image.new("L", (canvas.WIDTH, canvas.HEIGHT), 0)
        img.putpixel((0, 0), 255)
        img.putpixel((5, 9), 255)
        img.putpixel((127, 31), 255)
        data = canvas.encode_image(img)
        self.assertEqual(data[0], 1)
        self.assertEqual(data[(9 // 8) * 128 + 5], 1 << 1)
        self.assertEqual(data[(31 // 8) * 128 + 127], 1 << 7)
        decoded = canvas.decode_bitmap(data)
        self.assertEqual(decoded.getpixel((0, 0)), 255)
        self.assertEqual(decoded.getpixel((5, 9)), 255)
        self.assertEqual(decoded.getpixel((127, 31)), 255)
        self.assertEqual(decoded.getpixel((6, 9)), 0)

    def test_round_trip_all_pixels(self):
        img = Image.new("L", (canvas.WIDTH, canvas.HEIGHT), 0)
        for y in range(canvas.HEIGHT):
            for x in range(canvas.WIDTH):
                if (x + y) % 3 == 0:
                    img.putpixel((x, y), 255)
        data = canvas.encode_image(img)
        self.assertEqual(len(data), 512)
        out = canvas.decode_bitmap(data)
        self.assertEqual(img.tobytes(), out.tobytes())


if __name__ == "__main__":
    unittest.main()
