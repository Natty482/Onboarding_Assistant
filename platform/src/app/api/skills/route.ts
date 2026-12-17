import {NextResponse} from 'next/server';import {readJson,type Skill} from '@/lib/store';
export async function GET(){return NextResponse.json(await readJson<Skill[]>('skills.json'));}
