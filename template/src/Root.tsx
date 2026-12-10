import React,{useEffect,useState} from 'react';
import {AbsoluteFill,Composition,cancelRender,continueRender,delayRender,staticFile} from 'remotion';
import data from '../project.json';
import {CleanList} from './CleanList';
import {CloseupMint} from './CloseupMint';
import {NewsBanner} from './NewsBanner';
import {mediaPaths,validateProject,type Project} from './types';
const project=data as unknown as Project;
const renderers:Record<string,React.FC<{p:Project}>>={'clean-list':CleanList,'closeup-mint':CloseupMint,'news-banner':NewsBanner};
const Scene:React.FC=()=>{
  const [handle]=useState(()=>delayRender('Loading local project files'));
  useEffect(()=>{
    const ready=async()=>{
      validateProject(project);
      await Promise.all(mediaPaths(project).map(async src=>{const r=await fetch(staticFile(src),{method:'HEAD'});if(!r.ok)throw new Error(`Missing local asset: ${src}`);}));
      const faces=await Promise.all([new FontFace('SimpleReel',`url("${staticFile(project.font.regular)}")`,{weight:'400'}).load(),new FontFace('SimpleReel',`url("${staticFile(project.font.bold)}")`,{weight:'700'}).load()]);
      const fontSet=document.fonts as FontFaceSet & {add:(font:FontFace)=>void};
      faces.forEach(font=>fontSet.add(font));continueRender(handle);
    };
    ready().catch(e=>cancelRender(e));
  },[handle]);
  const Renderer=renderers[project.style.renderer];
  if(!Renderer)throw new Error(`No renderer registered: ${project.style.renderer}`);
  return <><style>{'*{box-sizing:border-box}'}</style><Renderer p={project}/></>;
};
const Cover:React.FC=()=>{
  const t=project.style.tokens;
  const mint=project.style.renderer==='closeup-mint';
  const news=project.style.renderer==='news-banner';
  const titleSize=Math.min(116,Math.max(76,t.titleSize*1.5));
  const top=news?190:mint?180:190;
  return <AbsoluteFill>
    <Scene/>
    <div dir={project.direction} style={{position:'absolute',top,left:40,right:40,zIndex:100,textAlign:'center',fontFamily:'SimpleReel,sans-serif',fontWeight:700,fontSize:titleSize,lineHeight:1.08,overflowWrap:'anywhere',color:mint?'#111':t.text,textShadow:mint?'none':'0 4px 8px #000b',letterSpacing:t.titleTracking}}>
      {mint?<span style={{display:'inline-block',background:'#fff',borderRadius:24,padding:'14px 26px',boxShadow:'0 5px 18px #0006'}}>{project.cover?.title??project.title}</span>
        :news?<span style={{display:'inline-block',maxWidth:'100%',background:t.bannerBg??'#ed1936',borderRadius:t.bannerRadius??18,padding:'18px 28px',boxShadow:'0 6px 18px #0008'}}>{project.cover?.title??project.title}</span>
        :<span style={{display:'inline-block',maxWidth:'100%',padding:'12px 22px',background:'#111b',boxShadow:'0 4px 16px #0005'}}>{project.cover?.title??project.title}</span>}
    </div>
  </AbsoluteFill>;
};
export const Root:React.FC=()=> <>
  <Composition id='Reel' component={Scene} width={1080} height={1920} fps={project.fps} durationInFrames={Math.round(project.durationSeconds*project.fps)}/>
  <Composition id='Cover' component={Cover} width={1080} height={1920} fps={project.fps} durationInFrames={Math.round(project.durationSeconds*project.fps)}/>
</>;
