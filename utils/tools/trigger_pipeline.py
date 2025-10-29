import argparse
import os
import sys
import yaml

from google.cloud import aiplatform


def parse_args():
    parser = argparse.ArgumentParser(description="Utility tool to trigger vertex pipelines jobs")
    parser.add_argument("--config_path", help="Pipeline config file", required=True)
    parser.add_argument("--pipeline_path", help="Pipeline path", required=False, default='pipeline.yaml')
    parser.add_argument("--project", help="Pipeline path", required=False, default=os.getenv("PROJECT_ID"))
    parser.add_argument("--region", help="Pipeline path", required=False, default="us-central1")
    parser.add_argument("--submit_pipeline_sync", help="Pipeline path", required=False, default="true")
    parser.add_argument("--enable_caching", help="Pipeline path", required=False, default="true")
    parser.add_argument("--schedule", help="Flag to schedule a pipeline", required=False, default="false")

    args = parser.parse_args()
    args.submit_pipeline_sync = str(args.submit_pipeline_sync).lower() in ('true', '1', 't')
    args.enable_caching = str(args.enable_caching).lower() in ('true', '1', 't')
    args.schedule = str(args.schedule).lower() in ('true', '1', 't')

    return args


def trigger_pipeline(
        project,
        region,
        pipeline_name,
        pipeline_path,
        pipeline_root,
        experiment_name,
        labels,
        pipeline_parameters,
        submit_pipeline_sync,
        enable_caching
):
    aiplatform.init(project=project, location=region)
    job = aiplatform.PipelineJob(
        display_name=pipeline_name,
        template_path=pipeline_path,
        location=region,
        pipeline_root=pipeline_root,
        parameter_values={
            "project": project,
            "region": region,
            **pipeline_parameters
        },
        labels=labels,
        enable_caching=enable_caching
    )
    job.submit(experiment=experiment_name)

    if submit_pipeline_sync:
        job.wait()


def schedule_pipeline(
        project,
        region,
        pipeline_name,
        pipeline_path,
        pipeline_root,
        labels,
        pipeline_parameters,
        enable_caching,
        cron,
        timezone
):
    aiplatform.init(project=project, location=region)

    schedules = aiplatform.PipelineJobSchedule.list(
        filter=f'display_name="{pipeline_name}"'
    )

    if schedules:
        print(f"Schedule '{pipeline_name}' already exists. Deleting it to create a new one.")
        for schedule in schedules:
            schedule.delete()

    pipeline_job = aiplatform.PipelineJob(
        display_name=pipeline_name,
        template_path=pipeline_path,
        pipeline_root=pipeline_root,
        parameter_values={
            "project": project,
            "region": region,
            **pipeline_parameters,
        },
        labels=labels,
        enable_caching=enable_caching,
    )

    job_schedule = aiplatform.PipelineJobSchedule.create(
        display_name=pipeline_name,
        cron=cron,
        pipeline_job=pipeline_job,
        time_zone=timezone,
    )
    print(f"Successfully scheduled pipeline '{pipeline_name}' with cron: {cron}")


if __name__ == "__main__":
    args = parse_args()
    config = yaml.safe_load(open(args.config_path))

    if args.schedule:
        if 'pipeline_schedule' not in config or 'timezone' not in config:
            print("Error: 'pipeline_schedule' and 'timezone' must be defined in the config file for scheduling.")
            sys.exit(1)
        schedule_pipeline(
            project=args.project,
            region=args.region,
            pipeline_path=args.pipeline_path,
            pipeline_root=f"gs://{args.project}-pipelines",
            pipeline_name=config['pipeline_name'],
            pipeline_parameters=config.get("pipeline_parameters", {}),
            labels=config.get("labels", {}),
            enable_caching=args.enable_caching,
            cron=config['pipeline_schedule'],
            timezone=config['timezone']
        )
    else:
        trigger_pipeline(
            project=args.project,
            region=args.region,
            pipeline_path=args.pipeline_path,
            pipeline_root=f"gs://{args.project}-pipelines",
            pipeline_name=config['pipeline_name'],
            experiment_name=config.get('experiment_name', config['pipeline_name']),
            pipeline_parameters=config.get("pipeline_parameters", {}),
            labels=config.get("labels", {}),
            submit_pipeline_sync=args.submit_pipeline_sync,
            enable_caching=args.enable_caching
        )
