import unittest

import build


class MarkdownTests(unittest.TestCase):
    def test_zone_fragment_preserves_spacing_and_escapes_text(self):
        source = 'Before\n```\n$ORIGIN example.\n\nname  IN TXT "<tag>"\n```\nAfter'
        self.assertEqual(
            build.render_markdown(source),
            '<p>Before</p>\n<pre><code>$ORIGIN example.\n\n'
            'name  IN TXT &quot;&lt;tag&gt;&quot;</code></pre>\n<p>After</p>',
        )
