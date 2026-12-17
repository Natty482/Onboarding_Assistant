import {NextResponse} from 'next/server';import {readJson,type RunLog} from '@/lib/store';
export async function GET(){return NextResponse.json(await readJson<RunLog[]>('execution_logs.json'));}
