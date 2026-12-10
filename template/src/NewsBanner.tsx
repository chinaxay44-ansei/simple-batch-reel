import React from 'react';
import {AbsoluteFill,Audio,OffthreadVideo,Sequence,staticFile,useVideoConfig} from 'remotion';
import {EmojiLayer,InsertLayer} from './CleanList';
import type {Project} from './types';

export const NewsBanner:React.FC<{p:Project}>=({p})=>{
  const {fps}=useVideoConfig();
  const t=p.style.tokens;
  return <AbsoluteFill lang={p.language} style={{background:t.background,fontFamily:'SimpleReel,Arial,sans-serif',overflow:'hidden'}}>
    <OffthreadVideo src={staticFile(p.speaker.src)} style={{width:'100%',height:'100%',objectFit:'cover',transform:`translate(${p.speaker.x}px,${p.speaker.y}px) scale(${p.speaker.scale})`,transformOrigin:'center center'}}/>

    <div style={{position:'absolute',top:t.titleTop,left:24,right:24,minHeight:t.bannerHeight,padding:`${t.bannerPadY}px ${t.bannerPadX}px`,borderRadius:t.bannerRadius,background:t.bannerBg,color:t.text,fontWeight:700,fontSize:t.titleSize,lineHeight:1.12,letterSpacing:t.titleTracking,textAlign:'center',boxShadow:'0 6px 18px #0005',zIndex:25,display:'flex',alignItems:'center',justifyContent:'center',gap:10,overflowWrap:'anywhere'}}>
      <span style={{textTransform:'uppercase'}}>{p.title}</span>
      <svg width="44" height="44" viewBox="0 0 48 48" role="img" aria-label="alert" style={{flexShrink:0}}>
        <path d="M8 8 4 4M40 8l4-4M24 4V0" fill="none" stroke="#ffd45c" strokeWidth="3.5" strokeLinecap="round"/>
        <path d="M11 27a13 13 0 0 1 26 0v5H11z" fill="#ffd45c" stroke="#d69c24" strokeWidth="1.5"/>
        <rect x="8" y="31" width="32" height="6" rx="3" fill="#4c9bd6"/>
        <rect x="5" y="37" width="38" height="6" rx="3" fill="#e8edf2"/>
      </svg>
    </div>
    {p.subline&&<div dir={p.direction} style={{position:'absolute',top:t.sublineTop,left:150,right:150,minHeight:52,padding:`${t.sublinePadY}px ${t.sublinePadX}px`,borderRadius:t.sublineRadius,background:t.sublineBg,color:t.sublineText,fontWeight:700,fontSize:t.sublineSize,lineHeight:1.12,textAlign:'center',boxShadow:'0 4px 12px #0004',zIndex:26,display:'flex',alignItems:'center',justifyContent:'center'}}>{p.subline}</div>}

    {p.inserts.map((item,i)=><Sequence key={i} from={Math.round(item.start*fps)} durationInFrames={Math.max(1,Math.round(item.end*fps)-Math.round(item.start*fps))}><InsertLayer p={p} item={item}/></Sequence>)}
    {p.emojis.map((e,i)=><Sequence key={i} from={Math.round(e.start*fps)} durationInFrames={Math.max(1,Math.round(e.end*fps)-Math.round(e.start*fps))}><EmojiLayer e={e}/></Sequence>)}
    {p.captions.map((cap,i)=><Sequence key={i} from={Math.round(cap.start*fps)} durationInFrames={Math.max(1,Math.round(cap.end*fps)-Math.round(cap.start*fps))}>
      <div dir={p.direction} lang={p.language} style={{position:'absolute',top:t.captionTop,left:48,right:48,maxWidth:t.captionMaxWidth,margin:'0 auto',textAlign:'center',fontWeight:700,fontSize:t.captionSize,lineHeight:1.08,color:t.captionText,WebkitTextStroke:`${t.captionStroke}px #151515`,paintOrder:'stroke fill',textShadow:t.captionShadow,zIndex:30,overflowWrap:'anywhere'}}>{cap.text}</div>
    </Sequence>)}
    {p.sounds.map((s,i)=><Sequence key={i} from={Math.round(s.start*fps)}><Audio src={staticFile(s.src)} volume={s.volume??.14}/></Sequence>)}
  </AbsoluteFill>;
};
