import React,{useEffect,useState} from 'react';
import {Composition,cancelRender,continueRender,delayRender,staticFile} from 'remotion';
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
export const Root:React.FC=()=> <Composition id='Reel' component={Scene} width={1080} height={1920} fps={project.fps} durationInFrames={Math.round(project.durationSeconds*project.fps)}/>;
