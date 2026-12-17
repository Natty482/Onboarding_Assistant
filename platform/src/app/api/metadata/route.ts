import {NextResponse} from 'next/server';import {readJson,type Employee,type Skill,type Tool} from '@/lib/store';
export async function GET(){const [employees,skills,tools]=await Promise.all([readJson<Employee[]>('employees.json'),readJson<Skill[]>('skills.json'),readJson<Tool[]>('tools.json')]);return NextResponse.json({employees,skills,tools});}
