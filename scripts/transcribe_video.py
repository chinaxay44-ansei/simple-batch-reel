"""Extract audio and create an uncorrected timestamped SRT with Groq or Deepgram."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

# Configure API keys using environment variables; do not put credentials in repository files.

def run(command, **kwargs):
    return subprocess.run(command, check=True, capture_output=True, **kwargs)

def fmt(seconds):
    ms = round(max(0, seconds) * 1000)
    h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f'{h:02}:{m:02}:{s:02},{ms:03}'

def request(provider, audio, language):
    curl = shutil.which('curl')
    if not curl: raise RuntimeError('curl is required')
    if provider == 'groq':
        if audio.stat().st_size > 25_000_000: raise RuntimeError('Audio exceeds Groq free-tier 25 MB limit')
        key = os.environ.get('GROQ_API_KEY', '')
        url = 'https://api.groq.com/openai/v1/audio/transcriptions'
        args = ['-F', 'model=whisper-large-v3', '-F', 'response_format=verbose_json', '-F', 'temperature=0',
                '-F', 'timestamp_granularities[]=word', '-F', 'timestamp_granularities[]=segment',
                '-F', f'file=@{audio};type=audio/mpeg']
        if language: args += ['-F', f'language={language}']
        auth = 'Bearer '
    else:
        from urllib.parse import urlencode
        key = os.environ.get('DEEPGRAM_API_KEY', '')
        params = {'model': 'nova-3', 'smart_format': 'true', 'utterances': 'true'}
        if language: params['language'] = language
        else: params['detect_language'] = 'true'
        url = 'https://api.deepgram.com/v1/listen?' + urlencode(params)
        args = ['-H', 'Content-Type: audio/mpeg', '--data-binary', '@'+str(audio)]
        auth = 'Token '
    if not key or any(c in key for c in '\r\n"\\'): raise RuntimeError('API key missing or invalid')
    # Supplying Authorization via stdin prevents the credential appearing in process arguments.
    config = f'header = "Authorization: {auth}{key}"\n'
    with tempfile.TemporaryDirectory(prefix='reel-asr-', dir=str(audio.parent)) as temp:
        response = Path(temp)/'response.json'
        cmd = [curl, '--config', '-', '--silent', '--show-error', '--connect-timeout', '20', '--max-time', '180',
               '--output', str(response), '--write-out', '%{http_code}', *args, url]
        result = subprocess.run(cmd, input=config, capture_output=True, text=True, encoding='utf-8', errors='replace')
        if result.returncode: raise RuntimeError(f'network/transport failure (curl exit {result.returncode})')
        status = result.stdout.strip()[-3:]
        if status != '200': raise RuntimeError(f'HTTP {status or "unknown"}')
        try: return json.loads(response.read_text(encoding='utf-8'))
        except (OSError, ValueError): raise RuntimeError('Invalid JSON response')

def normalized(data, provider, duration):
    if provider == 'groq':
        transcript = data.get('text', '')
        words = data.get('words') or []
        detected = data.get('language')
    else:
        channel = data['results']['channels'][0]
        alt = channel['alternatives'][0]
        transcript = alt.get('transcript', '')
        words = alt.get('words') or []
        detected = channel.get('detected_language') or alt.get('languages')
    clean = []
    for w in words:
        start, end = float(w['start']), float(w['end'])
        text = str(w.get('punctuated_word') or w.get('word') or '').strip()
        if not text or start >= duration or end <= start: continue
        if clean and start < clean[-1]['start']:
            if clean[-1]['start'] - start > .5: raise RuntimeError('Word timestamps substantially out of order')
            start = clean[-1]['start']  # Small provider timestamp jitter; preserve word order.
        if end <= start: continue
        clean.append({'start': max(0, start), 'end': min(duration, end), 'word': text})
    if not transcript.strip() or not clean: raise RuntimeError('Empty transcript or missing word timestamps')
    if any(b['start'] < a['start'] for a,b in zip(clean,clean[1:])): raise RuntimeError('Word timestamps are out of order')
    return transcript, clean, detected

def render_srt(words):
    groups, group = [], []
    for w in words:
        if group and (len(group) >= 5 or w['start']-group[-1]['end'] > .45 or w['end']-group[0]['start'] > 3.1):
            groups.append(group); group=[]
        group.append(w)
    if group: groups.append(group)
    cues=[]
    for i,g in enumerate(groups):
        end=g[-1]['end']
        if i+1 < len(groups): end=min(end,groups[i+1][0]['start'])
        if round(end*1000) <= round(g[0]['start']*1000): raise RuntimeError('Overlapping word times prevent valid subtitle cues')
        cues.append(f"{i+1}\n{fmt(g[0]['start'])} --> {fmt(end)}\n" + ' '.join(w['word'] for w in g) + '\n')
    return '\n'.join(cues)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--video',required=True); p.add_argument('--out',required=True,help='new output directory')
    p.add_argument('--language',help='Optional ISO 639-1 language code, e.g. ar; omit to auto-detect')
    args=p.parse_args(); video=Path(args.video).expanduser().resolve(); out=Path(args.out).expanduser().resolve()
    if not video.is_file(): raise ValueError('Video file does not exist')
    if out.exists(): raise ValueError('Output already exists; choose a new directory to avoid overwriting results')
    for exe in ('ffmpeg','ffprobe','curl'):
        if not shutil.which(exe): raise ValueError(f'{exe} is required')
    meta=json.loads(run(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(video)]).stdout)
    if not any(s.get('codec_type')=='audio' for s in meta['streams']): raise ValueError('Video has no audio stream')
    duration=float(meta['format']['duration'])
    if duration <= 0: raise ValueError('Invalid media duration')
    out.mkdir(parents=True)
    audio=out/'audio.mp3'
    run(['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(video),'-map','0:a:0','-vn','-ac','1','-ar','16000','-c:a','libmp3lame','-b:a','64k',str(audio)])
    failures=[]
    for provider in ('groq','deepgram'):
        try:
            data=request(provider,audio,args.language)
            (out/(provider+'-response.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
            transcript,words,detected=normalized(data,provider,duration)
            srt=render_srt(words)
            (out/'raw-response.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
            (out/'raw-transcript.txt').write_text(transcript.strip()+'\n',encoding='utf-8')
            (out/'raw-subtitles.srt').write_text(srt,encoding='utf-8-sig')
            speech=[{'text':w['word'],'startMs':round(w['start']*1000),'endMs':round(w['end']*1000)} for w in words]
            (out/'speech-timing.json').write_text(json.dumps(speech,ensure_ascii=False,indent=1),encoding='utf-8')
            record={'provider':provider,'model':'whisper-large-v3' if provider=='groq' else 'nova-3',
                    'requestedLanguage':args.language,'detectedLanguage':detected,'durationSeconds':duration,
                    'wordCount':len(words),'status':'raw_requires_ai_review','failures':failures,
                    'timingNote':'Provider word timings grouped to cues; final end clipped to media duration; inspect alignment.',
                    'speechTiming':'speech-timing.json: raw ASR word timings; pass to the prepare script with --speech for word-by-word captions.'}
            (out/'result.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
            print(json.dumps(record,ensure_ascii=False)); return 0
        except (RuntimeError,KeyError,IndexError,TypeError,ValueError) as e:
            failures.append({'provider':provider,'error':str(e)})
    (out/'failure.json').write_text(json.dumps({'failures':failures},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'status':'failed','failures':failures},ensure_ascii=False),file=sys.stderr); return 1

if __name__=='__main__':
    if hasattr(sys.stdout,'reconfigure'): sys.stdout.reconfigure(encoding='utf-8'); sys.stderr.reconfigure(encoding='utf-8')
    try: raise SystemExit(main())
    except (ValueError,OSError,subprocess.CalledProcessError) as e:
        print(json.dumps({'status':'error','error':str(e)},ensure_ascii=False),file=sys.stderr); raise SystemExit(1)
