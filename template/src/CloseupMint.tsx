import React from 'react';
import {AbsoluteFill,Audio,OffthreadVideo,Sequence,staticFile,useCurrentFrame,useVideoConfig} from 'remotion';
import {InsertLayer,EmojiLayer} from './CleanList';
import type {Project} from './types';

export const CloseupMint:React.FC<{p:Project}>=({p})=>{
  const frame=useCurrentFrame();const {fps}=useVideoConfig();const sec=frame/fps;
  const t=p.style.tokens;const cap=p.captions.find(c=>sec>=c.start&&sec<c.end);
  const heading=p.headlineChanges.filter(h=>sec>=h.at).at(-1)??p;
  const titleLines=heading.title.split('\n').filter(Boolean);
  return <AbsoluteFill lang={p.language} style={{background:t.background,fontFamily:'SimpleReel,sans-serif',overflow:'hidden'}}>
    <OffthreadVideo src={staticFile(p.speaker.src)} style={{width:'100%',height:'100%',objectFit:'cover',transform:`translate(${p.speaker.x}px,${p.speaker.y}px) scale(${p.speaker.scale})`,transformOrigin:'center center'}}/>
    {sec>=(t.titleDelay??0.5)&&sec<(t.titleDelay??0.5)+(t.titleDuration??5.1)&&<div dir={p.direction} style={{position:'absolute',top:t.titleTop,left:40,right:40,textAlign:'center',fontSize:t.titleSize,lineHeight:1.24,fontWeight:700,color:t.text,zIndex:25}}>
      {titleLines.map((line,i)=><div key={i}><span style={{background:'#fff',borderRadius:16,padding:'4px 14px',boxShadow:'0 2px 4px #0003',boxDecorationBreak:'clone'}}>{line}</span></div>)}
      {heading.subline&&<div><span style={{background:'#fff',borderRadius:16,padding:'4px 14px',fontSize:t.sublineSize,boxDecorationBreak:'clone'}}>{heading.subline}</span></div>}
    </div>}
    {p.inserts.map((item,i)=><Sequence key={i} from={Math.round(item.start*fps)} durationInFrames={Math.max(1,Math.round(item.end*fps)-Math.round(item.start*fps))}><InsertLayer p={p} item={item}/></Sequence>)}
    {p.emojis.map((e,i)=><Sequence key={i} from={Math.round(e.start*fps)} durationInFrames={Math.max(1,Math.round(e.end*fps)-Math.round(e.start*fps))}><EmojiLayer e={e}/></Sequence>)}
    {cap&&<div dir={p.direction} style={{position:'absolute',top:t.captionTop,left:(1080-t.captionMaxWidth)/2,right:(1080-t.captionMaxWidth)/2,textAlign:'center',fontSize:t.captionSize,lineHeight:1.05,fontWeight:700,color:t.captionText,WebkitTextStroke:`${t.captionStroke??6}px #111`,paintOrder:'stroke fill',textShadow:'0 3px 2px #111',zIndex:30,overflowWrap:'anywhere'}}>
      {cap.words?.length?cap.words.map((w,i)=><React.Fragment key={i}><span style={{color:sec>=w.start&&sec<w.end?t.captionAccent:t.captionText}}>{w.text.toLocaleUpperCase()}</span>{i<cap.words!.length-1?' ':''}</React.Fragment>):cap.text.toLocaleUpperCase()}
    </div>}
    {p.sounds.map((s,i)=><Sequence key={i} from={Math.round(s.start*fps)}><Audio src={staticFile(s.src)} volume={s.volume??.14}/></Sequence>)}
  </AbsoluteFill>;
};
