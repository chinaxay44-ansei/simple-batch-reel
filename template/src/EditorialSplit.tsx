import React from 'react';
import {AbsoluteFill,Audio,OffthreadVideo,Sequence,staticFile,useCurrentFrame,useVideoConfig} from 'remotion';
import type {Project} from './types';
import {MusicBed} from './fx/layers';

export const editorialColors=(p:Project,sec:number)=>{
  const sections=p.editorial!.sections;
  const index=sections.reduce((last,s,i)=>sec>=s.at?i:last,0);
  const section=sections[index];
  const dark=section.dark??index%3===0;
  return {section,dark,bg:dark?'#45593e':'#fefad7',fg:dark?'#fefad7':'#45593e'};
};

export const EditorialSplit:React.FC<{p:Project}>=({p})=>{
  const frame=useCurrentFrame();const {fps}=useVideoConfig();const sec=frame/fps;
  const t=p.style.tokens;const {section,bg,fg}=editorialColors(p,sec);
  const caption=p.captions.find(c=>sec>=c.start&&sec<c.end);
  const words=caption?.words;
  const visible=words?.length?words.filter(w=>sec>=w.start):[];
  const emphasis=words?.reduce((best,w,i)=>w.text.replace(/[^\p{L}\p{N}]/gu,'').length>words[best].text.replace(/[^\p{L}\p{N}]/gu,'').length?i:best,0)??-1;
  const outro=p.editorial?.outro;
  const insetTop=t.imageY;const headTop=t.stickerY;
  const videoTop=t.speakerOffsetY??-740;
  const videoStyle:React.CSSProperties={position:'absolute',width:t.imageWidth,height:'auto',top:videoTop+p.speaker.y,left:p.speaker.x,transform:`scale(${p.speaker.scale})`,transformOrigin:'center top'};
  return <AbsoluteFill lang={p.language} style={{background:bg,color:fg,overflow:'hidden',fontFamily:'SimpleReel,serif',fontOpticalSizing:'none',fontVariationSettings:'"opsz" 8'}}>
    {outro&&sec>=outro.at?<>
      <OffthreadVideo src={staticFile(p.speaker.src)} style={{width:'100%',height:'100%',objectFit:'cover'}}/>
      <div dir={p.direction} style={{position:'absolute',left:96,right:96,top:1200,background:'#45593edc',borderRadius:28,padding:'26px 30px',textAlign:'center',color:'#fefad7'}}>
        {outro.eyebrow&&<div style={{fontSize:40}}>{outro.eyebrow}</div>}
        <div style={{fontWeight:900,fontSize:108,lineHeight:1,overflowWrap:'anywhere'}}>{outro.title}</div>
        {outro.subline&&<div style={{fontSize:36}}>{outro.subline}</div>}
      </div>
      {caption&&<div dir={p.direction} style={{position:'absolute',top:1660,left:70,right:70,textAlign:'center',fontSize:t.captionSize,lineHeight:1.12,fontWeight:700,color:'#fff',textShadow:'0 2px 5px #000,0 2px 10px #000'}}>{caption.text}</div>}
    </>:<>
      <div dir={p.direction} style={{position:'absolute',top:t.titleTop,left:30,right:30,textAlign:'center',fontSize:section.title.length>2?t.titleSize*.75:t.titleSize,fontWeight:900,lineHeight:1,letterSpacing:t.titleTracking,overflowWrap:'anywhere'}}>{section.title}</div>
      {section.subline&&<div dir={p.direction} style={{position:'absolute',top:t.editorialSublineTop??512,left:30,right:30,textAlign:'center',fontStyle:'italic',fontWeight:600,fontSize:t.sublineSize,lineHeight:1}}>{section.subline}</div>}
      {caption&&<div dir={p.direction} style={{position:'absolute',top:t.captionTop,left:(1080-t.captionMaxWidth)/2,right:(1080-t.captionMaxWidth)/2,textAlign:'center',fontSize:t.captionSize,lineHeight:1.12,fontWeight:650,overflowWrap:'anywhere'}}>{words?.length?visible.map((word,i)=><React.Fragment key={i}><span style={i===emphasis&&word.text.length>=6?{fontSize:'1.25em',fontWeight:900,fontStyle:'italic'}:{}}>{word.text}</span>{i<visible.length-1?' ':''}</React.Fragment>):caption.text}</div>}
      <div style={{position:'absolute',left:t.imageX,top:insetTop,width:t.imageWidth,height:t.imageHeight,overflow:'hidden',borderRadius:'28px 28px 0 0'}}>
        <OffthreadVideo src={staticFile(p.speaker.src)} style={videoStyle}/>
      </div>
      <div style={{position:'absolute',left:t.imageX,top:headTop,width:t.imageWidth,height:insetTop-headTop,overflow:'hidden',pointerEvents:'none'}}>
        <OffthreadVideo src={staticFile(p.editorial!.headSrc)} transparent muted style={{...videoStyle,top:videoTop+p.speaker.y+(insetTop-headTop)}}/>
      </div>
    </>}
    {p.sounds.map((s,i)=><Sequence key={i} from={Math.round(s.start*fps)}><Audio src={staticFile(s.src)} volume={s.volume??.14}/></Sequence>)}
    <MusicBed p={p}/>
  </AbsoluteFill>;
};
