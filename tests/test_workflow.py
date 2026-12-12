"""Offline behavioral checks using real tiny video/image files on the work drive."""
from __future__ import annotations
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / 'scripts'))
from prepare import PrepareError, prepare, read_json


class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
            raise unittest.SkipTest('ffmpeg/ffprobe required for real-media tests')
        parent = Path(os.environ.get('SIMPLE_REEL_TEST_DIR', str(SKILL.parent / 'validation'))).resolve()
        parent.mkdir(parents=True, exist_ok=True)
        cls.temp = tempfile.TemporaryDirectory(prefix='simple-reel-tests-', dir=parent)
        cls.root = Path(cls.temp.name)
        cls.video = cls.root / 'speaker source.mp4'
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-f', 'lavfi', '-i', 'color=c=navy:s=180x320:r=25:d=1', '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=mono', '-t', '1', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(cls.video)], check=True, capture_output=True)
        cls.head = cls.root / 'head.webm'
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-f', 'lavfi', '-i', 'color=c=white@0.5:s=180x320:r=25:d=1,format=rgba', '-c:v', 'libvpx-vp9', '-pix_fmt', 'yuva420p', '-auto-alt-ref', '0', '-deadline', 'realtime', str(cls.head)], check=True, capture_output=True)
        from PIL import Image
        Image.new('RGBA', (32, 32), (20, 100, 60, 0)).save(cls.root / 'transparent.png')
        Image.new('RGB', (32, 32), 'green').save(cls.root / 'opaque.png')

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, 'temp'):
            cls.temp.cleanup()

    def setUp(self):
        self.case = self.root / self._testMethodName
        self.case.mkdir()
        self.plan = {'style': 'clean-list', 'title': 'Test reel', 'subline': '(local test)', 'status': 'ready', 'outputName': 'test-reel', 'assets': {'transparent': '../transparent.png', 'opaque': '../opaque.png', 'clip': '../speaker source.mp4'}}
        self.captions = {'reviewed': True, 'language': 'en', 'captions': [{'text': 'Hello world.', 'start': .1, 'end': .9}]}
        self.plan_path = self.case / 'plan.json'
        self.caps_path = self.case / 'reviewed.json'
        self.out = self.case / 'portable project'
        self.write()

    def write(self):
        self.plan_path.write_text(json.dumps(self.plan), encoding='utf-8')
        self.caps_path.write_text(json.dumps(self.captions), encoding='utf-8')

    def run_prepare(self):
        return prepare(self.video, self.caps_path, self.plan_path, self.out)

    def test_project_copies_only_local_referenced_assets_and_fonts(self):
        self.plan['inserts'] = [{'kind': 'sticker', 'src': 'transparent', 'start': .1, 'end': .9}]
        self.write()
        result = self.run_prepare()
        self.assertEqual(result['status'], 'prepared')
        project = read_json(self.out / 'project.json')
        self.assertEqual(project['durationSeconds'], 1.0)
        self.assertEqual(project['outputName'], 'test-reel')
        self.assertNotIn('words', project['captions'][0])
        self.assertEqual(project['inserts'][0]['src'], 'assets/media/transparent.png')
        for relative in [project['speaker']['src'], *project['font'].values(), project['inserts'][0]['src']]:
            self.assertTrue((self.out / 'public' / relative).is_file())
        self.assertFalse((self.out / 'public/assets/media/opaque.png').exists())
        self.assertNotIn(str(self.root), (self.out / 'project.json').read_text(encoding='utf-8'))
        self.assertIn('00:00:00,100 --> 00:00:00,900\nHello world.', (self.out / 'captions.srt').read_text(encoding='utf-8'))
        self.assertEqual(read_json(self.out / 'reviewed-captions.json'), self.captions)
        original = (self.out / 'project.json').read_bytes()
        with self.assertRaisesRegex(PrepareError, 'already exists'):
            self.run_prepare()
        self.assertEqual((self.out / 'project.json').read_bytes(), original)

    def test_raw_asr_and_mismatched_corrected_words_are_rejected(self):
        self.captions['reviewed'] = False
        self.write()
        with self.assertRaisesRegex(PrepareError, 'AI-reviewed'):
            self.run_prepare()
        self.assertFalse(self.out.exists())
        self.captions['reviewed'] = True
        self.captions['captions'][0]['words'] = [{'text': 'Wrong', 'start': .1, 'end': .9}]
        self.write()
        with self.assertRaisesRegex(PrepareError, 'words do not match'):
            self.run_prepare()
        self.assertFalse(self.out.exists())

    def test_opaque_sticker_and_short_video_are_rejected(self):
        self.plan['inserts'] = [{'kind': 'sticker', 'src': 'opaque', 'start': .1, 'end': .9}]
        self.write()
        with self.assertRaisesRegex(PrepareError, 'no transparent pixels'):
            self.run_prepare()
        self.plan['inserts'] = [{'kind': 'video', 'src': 'clip', 'start': .1, 'end': .9, 'trim': .5}]
        self.write()
        with self.assertRaisesRegex(PrepareError, 'too short'):
            self.run_prepare()
        self.assertFalse(self.out.exists())

    def test_music_camera_and_image_motion_are_carried_into_project(self):
        self.plan['assets']['photo'] = '../opaque.png'
        self.plan['inserts'] = [{'kind': 'image', 'src': 'photo', 'start': .1, 'end': .9, 'motion': 'static'}]
        self.plan['music'] = {'src': 'clip', 'volume': .2, 'duck': .3, 'loop': False}
        self.plan['speaker'] = {'camera': {'punch': 'auto', 'punchScale': 1.1, 'grade': 'warm'}}
        self.write()
        self.run_prepare()
        project = read_json(self.out / 'project.json')
        self.assertEqual(project['music'], {'src': 'assets/media/clip.mp4', 'volume': .2, 'duck': .3, 'loop': False})
        self.assertEqual(project['speaker']['camera'], {'punch': 'auto', 'punchScale': 1.1, 'grade': 'warm'})
        self.assertEqual(project['inserts'][0]['motion'], 'static')
        self.assertTrue((self.out / 'src/fx/reelfx.tsx').is_file())

    def test_invalid_music_and_camera_are_rejected(self):
        self.plan['music'] = {'src': 'clip', 'volume': .9}
        self.write()
        with self.assertRaisesRegex(PrepareError, 'music.volume'):
            self.run_prepare()
        self.plan['music'] = {'src': 'clip'}
        self.plan['speaker'] = {'camera': {'punchScale': 1.6}}
        self.write()
        with self.assertRaisesRegex(PrepareError, 'punchScale'):
            self.run_prepare()

    def test_unknown_token_and_caption_overrun_are_rejected(self):
        self.plan['tokenOverrides'] = {'captionSizTypo': 50}
        self.write()
        with self.assertRaisesRegex(PrepareError, 'Unknown tokenOverrides'):
            self.run_prepare()
        self.plan.pop('tokenOverrides')
        self.captions['captions'][0]['end'] = 2
        self.write()
        with self.assertRaisesRegex(PrepareError, 'must be <='):
            self.run_prepare()

    def test_news_banner_style_prepares_two_top_images(self):
        self.plan.update(style='news-banner', title='ETF BASICS: FOUR POINTS', subline='(A beginner guide)')
        self.plan['assets'] = {'chart': '../opaque.png', 'phone': '../opaque.png'}
        self.plan['inserts'] = [
            {'start': 0, 'end': 1, 'kind': 'image', 'src': 'chart', 'x': 50, 'y': 50, 'width': 440, 'height': 220},
            {'start': 0, 'end': 1, 'kind': 'image', 'src': 'phone', 'x': 590, 'y': 50, 'width': 440, 'height': 220},
        ]
        self.write()
        result = self.run_prepare()
        self.assertEqual(result['style'], 'news-banner')
        project = read_json(self.out / 'project.json')
        self.assertEqual(project['style']['renderer'], 'news-banner')
        self.assertEqual(len(project['inserts']), 2)
        self.assertTrue(all((self.out / 'public' / item['src']).is_file() for item in project['inserts']))

    def test_news_banner_rejects_unsupported_list_overlays(self):
        self.plan.update(style='news-banner', list=[{'at': .2, 'text': 'A POINT'}])
        self.write()
        with self.assertRaisesRegex(PrepareError, 'does not support list or headlineChanges'):
            self.run_prepare()
        self.assertFalse(self.out.exists())

    def test_editorial_prepares_portable_foreground_and_sections(self):
        self.plan.update(style='editorial-split', editorial={
            'headSrc': 'head', 'sections': [{'at': 0, 'title': '01', 'subline': 'chapter', 'dark': False}],
            'outro': {'at': .8, 'title': 'Thanks', 'subline': 'See you'},
        })
        self.plan['assets']['head'] = '../head.webm'
        self.write()
        self.run_prepare()
        project = read_json(self.out / 'project.json')
        self.assertEqual(project['editorial']['headSrc'], 'assets/media/head.webm')
        self.assertEqual(project['editorial']['sections'][0]['title'], '01')
        for relative in [project['editorial']['headSrc'], *project['font'].values()]:
            self.assertTrue((self.out / 'public' / relative).is_file())
        self.assertIn('italic', project['font'])

    def test_editorial_rejects_missing_alpha_and_unordered_sections(self):
        self.plan.update(style='editorial-split', editorial={
            'headSrc': 'clip', 'sections': [{'at': 0, 'title': '01'}],
        })
        self.write()
        with self.assertRaisesRegex(PrepareError, 'VP9 WebM'):
            self.run_prepare()
        self.plan['assets']['head'] = '../head.webm'
        self.plan['editorial'] = {'headSrc': 'head', 'sections': [{'at': .2, 'title': '01'}]}
        self.write()
        with self.assertRaisesRegex(PrepareError, 'start at 0'):
            self.run_prepare()
        self.assertFalse(self.out.exists())

    def test_prepare_includes_style_cover_frame_and_title(self):
        self.plan['cover'] = {'timeSeconds': .5, 'title': 'A useful cover title'}
        self.write()
        self.run_prepare()
        project = read_json(self.out / 'project.json')
        self.assertEqual(project['cover'], {'timeSeconds': .5, 'title': 'A useful cover title'})
        self.out.rename(self.case / 'first project')
        self.out = self.case / 'second project'
        self.plan['cover']['timeSeconds'] = 2
        self.write()
        with self.assertRaisesRegex(PrepareError, 'cover.timeSeconds.*duration'):
            self.run_prepare()

    def test_font_glyph_gap_is_actionable(self):
        self.plan['title'] = 'A \U0010ffff'
        self.write()
        with self.assertRaisesRegex(PrepareError, 'lacks required characters'):
            self.run_prepare()
        self.assertFalse(self.out.exists())

    def test_batch_keeps_success_after_an_independent_job_failure(self):
        bad = self.case / 'unreviewed.json'
        bad.write_text(json.dumps({**self.captions, 'reviewed': False}), encoding='utf-8')
        manifest = self.case / 'jobs.json'
        manifest.write_text(json.dumps({'jobs': [
            {'id': 'bad', 'video': '../speaker source.mp4', 'captions': 'unreviewed.json', 'plan': 'plan.json', 'out': 'bad-out'},
            {'id': 'good', 'video': '../speaker source.mp4', 'captions': 'reviewed.json', 'plan': 'plan.json', 'out': 'good-out'},
        ]}), encoding='utf-8')
        report = self.case / 'report.json'
        command = [sys.executable, str(SKILL / 'scripts/batch.py'), '--manifest', str(manifest), '--report', str(report)]
        result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace')
        self.assertEqual(result.returncode, 1, result.stderr)
        data = read_json(report)
        self.assertTrue(data['complete'])
        self.assertEqual([x['status'] for x in data['results']], ['failed', 'prepared'])
        self.assertFalse((self.case / 'bad-out').exists())
        self.assertTrue((self.case / 'good-out/project.json').is_file())
        self.assertEqual(subprocess.run(command, capture_output=True).returncode, 1)
        self.assertEqual(read_json(report), data)

    def test_prepare_defaults_to_video_directory_and_never_overwrites(self):
        video = self.case / 'my clip.mp4'
        shutil.copy2(self.video, video)
        expected = self.case / 'my clip_包装'
        result = prepare(video, self.caps_path, self.plan_path)
        self.assertEqual(Path(result['project']), expected)
        self.assertEqual(read_json(expected / 'project.json')['outputName'], 'test-reel')
        before = (expected / 'project.json').read_bytes()
        with self.assertRaisesRegex(PrepareError, 'already exists'):
            prepare(video, self.caps_path, self.plan_path)
        self.assertEqual((expected / 'project.json').read_bytes(), before)

    def test_default_output_name_is_video_name_plus_suffix(self):
        self.plan.pop('outputName')
        self.write()
        self.run_prepare()
        self.assertEqual(read_json(self.out / 'project.json')['outputName'], 'speaker source_包装后')

    def test_batch_defaults_next_to_video_and_links_compatible_profile(self):
        video = self.case / 'batch clip.mp4'
        shutil.copy2(self.video, video)
        profile = self.case / 'shared' / 'profiles' / 'compatible'
        profile.mkdir(parents=True)
        for name in ('package.json', 'package-lock.json'):
            shutil.copy2(SKILL / 'template' / name, profile / name)
        bindir = profile / 'node_modules' / '.bin'
        bindir.mkdir(parents=True)
        (bindir / ('remotion.cmd' if os.name == 'nt' else 'remotion')).write_text('stub', encoding='utf-8')
        manifest = self.case / 'jobs.json'
        manifest.write_text(json.dumps({'jobs': [{'id': 'one', 'video': video.name, 'captions': 'reviewed.json', 'plan': 'plan.json'}]}), encoding='utf-8')
        report = self.case / 'report.json'
        cmd = [sys.executable, str(SKILL / 'scripts/batch.py'), '--manifest', str(manifest), '--report', str(report), '--shared-root', str(self.case / 'shared')]
        result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
        self.assertEqual(result.returncode, 0, result.stderr)
        out = self.case / 'batch clip_包装'
        self.assertEqual(read_json(report)['results'][0]['out'], str(out))
        self.assertTrue((out / 'node_modules' / '.bin' / ('remotion.cmd' if os.name == 'nt' else 'remotion')).is_file())
        self.assertTrue((out / 'project.json').is_file())
        self.assertNotEqual(subprocess.run(cmd + ['--install'], capture_output=True).returncode, 0)


class SharedCodeTests(unittest.TestCase):
    def test_shared_files_match_talking_head_reel_when_installed(self):
        candidates = [Path(os.path.abspath(__file__)).parents[2] / 'talking-head-reel', SKILL.parent / 'talking-head-reel', Path.home() / '.codex/skills/talking-head-reel']
        other = next((c for c in candidates if c.is_dir()), None)
        if other is None:
            self.skipTest('talking-head-reel not installed next to this skill')
        pairs = [('template/src/fx/reelfx.tsx', 'assets/starter/src/fx/reelfx.tsx')] + [
            (f'scripts/{n}', f'scripts/{n}') for n in ('transcribe_video.py', 'media_assets.py', 'runninghub_image.py', 'link_shared_deps.py')]
        for mine, theirs in pairs:
            a = (SKILL / mine).read_bytes().replace(b'\r\n', b'\n')
            b = (other / theirs).read_bytes().replace(b'\r\n', b'\n')
            self.assertEqual(a, b, f'{mine} differs from talking-head-reel/{theirs}; copy the newer one over')


if __name__ == '__main__':
    unittest.main()
