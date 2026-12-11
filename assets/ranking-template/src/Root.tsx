import type {CalculateMetadataFunction} from 'remotion';
import {Composition, staticFile} from 'remotion';
import {RankingVideo, RankingCover, type VideoConfig} from './Video';

type Props = {configUrl: string; config: VideoConfig | null};
const calculateMetadata: CalculateMetadataFunction<Props> = async ({props}) => {
  const response = await fetch(staticFile(props.configUrl));
  if (!response.ok) throw new Error(`Cannot load ${props.configUrl}: ${response.status}`);
  const config: VideoConfig = await response.json();
  if (!config.width || !config.height || !config.fps || !config.durationSeconds) {
    throw new Error('config.json must include positive width, height, fps and durationSeconds.');
  }
  return {width:config.width, height:config.height, fps:config.fps,
    durationInFrames:Math.ceil(config.durationSeconds * config.fps),
    props:{...props, config}};
};
export const Root = () => <><Composition id="RankingVideo" component={RankingVideo}
  width={1080} height={1920} fps={30} durationInFrames={360}
  defaultProps={{configUrl:'config.json', config:null}}
  calculateMetadata={calculateMetadata}/><Composition id="RankingCover" component={RankingCover}
  width={1080} height={1920} fps={30} durationInFrames={360}
  defaultProps={{configUrl:'config.json', config:null}} calculateMetadata={calculateMetadata}/></>;
