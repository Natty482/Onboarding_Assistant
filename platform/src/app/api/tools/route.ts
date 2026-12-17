import {NextResponse} from 'next/server';
import {readJson,type Tool} from '@/lib/store';
export async function GET(){return NextResponse.json(await readJson<Tool[]>('tools.json'));}
