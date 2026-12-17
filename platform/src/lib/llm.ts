import type {Skill} from './store';
const jsonSkills=new Set(['structuring','decision','risk']);
function parseJson(content:string):unknown{const clean=content.trim().replace(/^```(?:json)?\s*/i,'').replace(/\s*```$/,'');return JSON.parse(clean) as unknown;}
export async function callSkill(skill:Skill,input:unknown):Promise<unknown|null>{
  const key=process.env.LLM_API_KEY;
  if(!key)return null;
  const base=(process.env.LLM_BASE_URL||'https://api.openai.com/v1').replace(/\/$/,'');
  const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),20000);
  try{const response=await fetch(`${base}/chat/completions`,{method:'POST',headers:{Authorization:`Bearer ${key}`,'Content-Type':'application/json'},body:JSON.stringify({model:skill.model||process.env.LLM_MODEL||'gpt-4o-mini',temperature:skill.temperature,max_tokens:skill.max_tokens,messages:[{role:'system',content:skill.prompt},{role:'user',content:JSON.stringify(input)}]}),signal:controller.signal});if(!response.ok)throw Error(`LLM HTTP ${response.status}`);const body=await response.json() as {choices?:{message?:{content?:string}}[]};const content=body.choices?.[0]?.message?.content?.trim();if(!content)throw Error('大模型返回空内容');if(jsonSkills.has(skill.id))return parseJson(content);return skill.id==='process'?{message:content}:skill.id==='policy_qa'?{answer:content}:{reply:content};}finally{clearTimeout(timer);}
}
