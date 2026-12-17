import {open,readFile,writeFile,rename,unlink} from 'node:fs/promises';
import path from 'node:path';
export const dataDir=path.join(process.cwd(),'data');
// Keep local edits and test history separate from the published fixtures.
function storagePath(file:string){
  return path.join(dataDir, ['skills.json','tools.json','execution_logs.json'].includes(file) ? 'local-'+file : file);
}
export async function readJson<T>(file:string):Promise<T>{
  try {
    return JSON.parse(await readFile(storagePath(file),'utf8')) as T;
  } catch(error) {
    if((error as NodeJS.ErrnoException).code!=='ENOENT') throw error;
    if(file==='execution_logs.json') return [] as T;
    if(file!=='skills.json' && file!=='tools.json') throw error;
    return JSON.parse(await readFile(path.join(dataDir,file),'utf8')) as T;
  }
}
export async function updateJson<T>(file:string,change:(current:T)=>T):Promise<T>{
 const dest=storagePath(file);const lock=dest+'.lock';let handle:Awaited<ReturnType<typeof open>>|undefined;
 for(let attempt=0;attempt<100;attempt++){try{handle=await open(lock,'wx');break;}catch(error){if((error as NodeJS.ErrnoException).code!=='EEXIST')throw error;await new Promise(resolve=>setTimeout(resolve,20));}}
 if(!handle)throw Error(`JSON 文件写入繁忙：${file}`);
 const temp=`${dest}.${crypto.randomUUID()}.tmp`;
 try{const current=await readJson<T>(file);const next=change(current);await writeFile(temp,JSON.stringify(next,null,2),'utf8');await rename(temp,dest);return next;}finally{await handle.close();await unlink(lock).catch(()=>{});await unlink(temp).catch(()=>{});}
}
export async function writeJson<T>(file:string,value:T):Promise<void>{await updateJson<T>(file,()=>value);}
export type Employee={employee_id:string;name:string;department:string;position:string;onboarding_date:string;onboarding_stage:string;manager:string;hr_contact:string;completed_task_ids:string[];account_status:string;device_status:string;access_status:string};
export type Task={task_id:string;task_name:string;department:string;position:string;stage:string;priority:string;required:boolean;dependency_tasks:string[];owner:string;deadline:string;description:string};
export type Contact={contact_id:string;name:string;role:string;department:string;email:string;business_phone:string;accessible_departments:string[]};
export type Policy={policy_id:string;type:string;name:string;version:string;effective_date:string;scope:string;summary:string;content:string;active:boolean};
export type Training={training_id:string;name:string;type:string;department:string;position:string;time:string;owner:string;format:string;required:boolean;completed_employee_ids:string[]};
export type Skill={id:string;name:string;description:string;prompt:string;model:string|null;temperature:number;max_tokens:number;enabled:boolean;last_test:{input:unknown;output:unknown;at:string}|null};
export type Tool={id:string;name:string;description:string;enabled:boolean;data_source:string;parameters?:{name:string;type:string;required:boolean;description:string}[]};
export type PlanStep={id:string;kind:'skill'|'tool';capability_id:string;name:string;goal:string;input:Record<string,unknown>;dependencies:string[];expected_output:string};
export type RunStep=PlanStep&{output:unknown;status:'success'|'error';error?:string};
export type RunLog={id:string;created_at:string;question:string;employee_id:string;mode:string;plan:PlanStep[];steps:RunStep[];reply:string;risk:unknown;errors:string[]};
